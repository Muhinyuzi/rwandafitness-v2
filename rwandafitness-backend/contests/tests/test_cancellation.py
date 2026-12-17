from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import Contest, ContestNotificationJob
from contests.services.cancellation import (
    cancel_contest,
    process_contest_cancellation_notifications,
)
from notifications.models import Notification

from .factories import (
    create_admin, create_staff, create_user, create_contest,
    create_open_contest, create_upcoming_contest, create_closed_contest,
    create_completed_contest, create_finalized_contest, create_draw,
    create_participation, create_eligible_participation,
    create_ineligible_participation, create_question_with_choices,
    create_participation_answer, create_notification_job,
    create_completed_notification_job,
)

Job = ContestNotificationJob
REASON = "Internal test cancellation reason."


@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class CancellationValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = create_admin()

    def test_invalid_reasons(self):
        contest = create_open_contest()
        for reason, code in ((None, "invalid_cancellation_reason"),
                             (123, "invalid_cancellation_reason"),
                             ("", "cancellation_reason_required"),
                             ("   ", "cancellation_reason_required"),
                             ("x" * 2001, "cancellation_reason_too_long")):
            with self.subTest(reason=reason):
                with self.assertRaises(ValidationError) as ctx:
                    cancel_contest(contest_id=contest.pk, operator=self.operator, reason=reason)
                self.assertEqual(ctx.exception.code, code)
        contest.refresh_from_db()
        self.assertEqual(contest.status, Contest.Status.PUBLISHED)
        self.assertFalse(contest.notification_jobs.exists())

    def test_unauthorized_operators(self):
        contest = create_open_contest()
        for operator in (None, create_user(), create_staff(), create_admin(is_active=False)):
            with self.subTest(operator=operator):
                with self.assertRaises(PermissionDenied):
                    cancel_contest(contest_id=contest.pk, operator=operator, reason=REASON)
        contest.refresh_from_db()
        self.assertEqual(contest.status, Contest.Status.PUBLISHED)
        self.assertFalse(contest.notification_jobs.exists())

    def test_staff_requires_both_permissions(self):
        contest = create_open_contest()
        staff = create_staff()
        permissions = Permission.objects.filter(content_type__app_label="contests",
                                                content_type__model="contest")
        staff.user_permissions.add(permissions.get(codename="change_contest"))
        with self.assertRaises(PermissionDenied):
            cancel_contest(contest_id=contest.pk, operator=staff, reason=REASON)
        staff.user_permissions.add(permissions.get(codename="cancel_contest"))
        staff = type(staff).objects.get(pk=staff.pk)
        result = cancel_contest(contest_id=contest.pk, operator=staff, reason=REASON)
        self.assertEqual(result.status, Contest.Status.CANCELED)

    def test_completed_and_finalized_contests_rejected(self):
        for factory in (create_completed_contest, create_finalized_contest):
            contest = factory()
            with self.subTest(contest=contest.pk):
                with self.assertRaises(ValidationError) as ctx:
                    cancel_contest(contest_id=contest.pk, operator=self.operator, reason=REASON)
                self.assertEqual(ctx.exception.code, "invalid_contest_status")
                contest.refresh_from_db()
                self.assertEqual(contest.status, Contest.Status.COMPLETED)
                self.assertFalse(contest.notification_jobs.exists())

    def test_closed_contest_with_draw_rejected(self):
        contest = create_closed_contest()
        create_draw(contest=contest)
        with self.assertRaises(ValidationError) as ctx:
            cancel_contest(contest_id=contest.pk, operator=self.operator, reason=REASON)
        self.assertEqual(ctx.exception.code, "contest_draw_exists")
        contest.refresh_from_db()
        self.assertEqual(contest.status, Contest.Status.CLOSED)

    def test_unknown_contest(self):
        with self.assertRaises(ValidationError) as ctx:
            cancel_contest(contest_id=-1, operator=self.operator, reason=REASON)
        self.assertEqual(ctx.exception.code, "contest_not_found")


@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class CancelContestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = create_admin()

    def cancel(self, contest, reason=REASON):
        return cancel_contest(contest_id=contest.pk, operator=self.operator, reason=reason)

    def test_allowed_statuses_and_audit(self):
        for factory in (create_contest, create_open_contest, create_upcoming_contest, create_closed_contest):
            contest = factory(is_featured=True)
            with self.subTest(contest=contest.pk):
                before = timezone.now()
                self.cancel(contest, "  " + REASON + "  ")
                contest.refresh_from_db()
                self.assertEqual(contest.status, Contest.Status.CANCELED)
                self.assertEqual(contest.canceled_by_id, self.operator.pk)
                self.assertEqual(contest.cancellation_reason, REASON)
                self.assertGreaterEqual(contest.canceled_at, before)
                self.assertLessEqual(contest.canceled_at, timezone.now())
                self.assertFalse(contest.is_featured)
                job = contest.notification_jobs.get(job_type=Job.JobType.CANCELLATION)
                self.assertEqual(job.status, Job.Status.PENDING)
                self.assertEqual(job.attempts, 0)

    def test_participation_and_answers_preserved(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        question, correct, _ = create_question_with_choices(contest=contest)
        answer = create_participation_answer(participation=participation, question=question, selected_choice=correct)
        original = type(participation).objects.filter(pk=participation.pk).values().get()
        original_answer = type(answer).objects.filter(pk=answer.pk).values().get()
        self.cancel(contest)
        self.assertEqual(type(participation).objects.filter(pk=participation.pk).values().get(), original)
        self.assertEqual(type(answer).objects.filter(pk=answer.pk).values().get(), original_answer)
        self.assertFalse(Notification.objects.filter(notification_type="contest_canceled").exists())

    def test_repeated_cancellation_preserves_metadata_and_job(self):
        contest = create_open_contest()
        first = self.cancel(contest)
        job = contest.notification_jobs.get(job_type=Job.JobType.CANCELLATION)
        second = cancel_contest(contest_id=contest.pk, operator=create_admin(), reason="Another reason")
        self.assertEqual(second.canceled_at, first.canceled_at)
        self.assertEqual(second.canceled_by_id, first.canceled_by_id)
        self.assertEqual(second.cancellation_reason, REASON)
        self.assertEqual(contest.notification_jobs.get(job_type=Job.JobType.CANCELLATION).pk, job.pk)

    def test_missing_cancellation_job_recovered(self):
        contest = create_open_contest()
        self.cancel(contest)
        contest.notification_jobs.filter(job_type=Job.JobType.CANCELLATION).delete()
        self.cancel(contest)
        self.assertEqual(contest.notification_jobs.filter(job_type=Job.JobType.CANCELLATION).count(), 1)

    def test_obsolete_jobs_canceled(self):
        for status in (Job.Status.PENDING, Job.Status.PROCESSING, Job.Status.FAILED):
            contest = create_closed_contest()
            with self.subTest(status=status):
                jobs = [create_notification_job(contest=contest, job_type=kind, status=status,
                                                started_at=timezone.now(), attempts=1)
                        for kind in (Job.JobType.CLOSURE, Job.JobType.RESULTS)]
                self.cancel(contest)
                for job in jobs:
                    job.refresh_from_db()
                    self.assertEqual(job.status, Job.Status.CANCELED)
                    self.assertIsNone(job.completed_at)
                    self.assertEqual(job.attempts, 1)

    def test_completed_job_preserved(self):
        contest = create_closed_contest()
        job = create_completed_notification_job(contest=contest)
        original = Job.objects.filter(pk=job.pk).values().get()
        self.cancel(contest)
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), original)

    def test_job_creation_failure_rolls_back_cancellation(self):
        contest = create_closed_contest(is_featured=True)
        job = create_notification_job(contest=contest)
        with patch("contests.services.notification_jobs.create_notification_job", side_effect=RuntimeError("Test failure")):
            with self.assertRaises(RuntimeError):
                self.cancel(contest)
        contest.refresh_from_db()
        job.refresh_from_db()
        self.assertEqual(contest.status, Contest.Status.CLOSED)
        self.assertIsNone(contest.canceled_at)
        self.assertIsNone(contest.canceled_by_id)
        self.assertEqual(contest.cancellation_reason, "")
        self.assertTrue(contest.is_featured)
        self.assertEqual(job.status, Job.Status.PENDING)
        self.assertEqual(contest.notification_jobs.count(), 1)


@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class CancellationBatchValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.contest = create_open_contest()
        cancel_contest(contest_id=cls.contest.pk, operator=create_admin(), reason=REASON)

    def assert_batch_error(self, code, **overrides):
        kwargs = {"contest_id": self.contest.pk, "batch_size": 500, "after_participation_id": 0}
        kwargs.update(overrides)
        with self.assertRaises(ValidationError) as ctx:
            process_contest_cancellation_notifications(**kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_invalid_batch_sizes(self):
        for value in (True, False, 1.0, "500", None, [], {}, 0, -1, 2001):
            with self.subTest(value=value):
                self.assert_batch_error("invalid_batch_size", batch_size=value)

    def test_invalid_cursors(self):
        for value in (True, False, 0.0, "0", None, [], {}, -1):
            with self.subTest(value=value):
                self.assert_batch_error("invalid_cursor", after_participation_id=value)

    def test_unknown_contest(self):
        self.assert_batch_error("contest_not_found", contest_id=-1)

    def test_non_canceled_contests(self):
        for factory in (create_contest, create_open_contest, create_closed_contest, create_completed_contest):
            self.assert_batch_error("contest_not_canceled", contest_id=factory().pk)


@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class CancellationNotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.contest = create_open_contest()
        cls.operator = create_admin()

    def cancel(self):
        cancel_contest(contest_id=self.contest.pk, operator=self.operator, reason=REASON)

    def process(self, **overrides):
        kwargs = {"contest_id": self.contest.pk, "batch_size": 500, "after_participation_id": 0}
        kwargs.update(overrides)
        return process_contest_cancellation_notifications(**kwargs)

    def notifications(self):
        return Notification.objects.filter(notification_type="contest_canceled", deduplication_key__startswith=f"contest:{self.contest.pk}:canceled:user:")

    def test_empty_batch(self):
        self.cancel()
        self.assertEqual(self.process(), {"contest_id": self.contest.pk, "processed_count": 0,
                         "created_count": 0, "existing_count": 0, "skipped_count": 0,
                         "last_participation_id": 0, "has_more": False})

    def test_recipients_and_private_reason_before_end(self):
        eligible = create_eligible_participation(contest=self.contest)
        ineligible = create_ineligible_participation(contest=self.contest)
        create_eligible_participation(contest=self.contest, user=create_user(is_active=False))
        create_participation(contest=self.contest, accepted_rules=False, is_eligible=False)
        create_eligible_participation(contest=create_open_contest())
        self.cancel()
        self.assertGreater(self.contest.ends_at, timezone.now())
        result = self.process()
        self.assertEqual(result["processed_count"], 2)
        self.assertEqual(result["created_count"], 2)
        self.assertSetEqual(set(self.notifications().values_list("user_id", flat=True)), {eligible.user_id, ineligible.user_id})
        for notification in self.notifications():
            self.assertEqual(notification.link, "/my-participations")
            self.assertEqual(notification.deduplication_key, f"contest:{self.contest.pk}:canceled:user:{notification.user_id}")
            self.assertNotIn(REASON, notification.message)
            self.assertNotIn(REASON, notification.title)

    def test_pagination_and_replay(self):
        participants = [create_eligible_participation(contest=self.contest) for _ in range(5)]
        self.cancel()
        cursor = 0
        for index, expected in enumerate((2, 2, 1)):
            result = self.process(batch_size=2, after_participation_id=cursor)
            self.assertEqual(result["processed_count"], expected)
            self.assertEqual(result["created_count"], expected)
            self.assertEqual(result["has_more"], index < 2)
            replay = self.process(batch_size=2, after_participation_id=cursor)
            self.assertEqual(replay["existing_count"], expected)
            self.assertEqual(replay["created_count"], 0)
            self.assertEqual(replay["last_participation_id"], result["last_participation_id"])
            cursor = result["last_participation_id"]
        self.assertEqual(cursor, participants[-1].pk)
        self.assertEqual(self.notifications().count(), 5)
        empty = self.process(after_participation_id=cursor)
        self.assertEqual(empty["processed_count"], 0)
        self.assertEqual(empty["last_participation_id"], cursor)

    def test_batch_does_not_update_job_progress(self):
        create_eligible_participation(contest=self.contest)
        self.cancel()
        job = self.contest.notification_jobs.get(job_type=Job.JobType.CANCELLATION)
        original = Job.objects.filter(pk=job.pk).values().get()
        self.process()
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), original)

    def test_notification_failure_propagates(self):
        create_eligible_participation(contest=self.contest)
        self.cancel()
        with patch("contests.services.cancellation.notify_contest_canceled", side_effect=RuntimeError("Test failure")):
            with self.assertRaises(RuntimeError):
                self.process()
        self.assertFalse(self.notifications().exists())
