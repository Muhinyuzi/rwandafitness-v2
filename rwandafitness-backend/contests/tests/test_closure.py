from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
)

from contests.services.closure import (
    validate_contest_for_closure,
    close_contest,
    process_contest_closure_notifications,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_contest,
    create_open_contest,
    create_upcoming_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_eligible_participation,
    create_ineligible_participation,
    create_participation,
    create_notification_job,
    create_completed_notification_job,
)


Job = ContestNotificationJob


# =========================================================
# CLOSURE VALIDATION TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ClosureValidationTests(TestCase):

    def assert_validation_error(
        self,
        contest,
        expected_code,
    ):

        with self.assertRaises(ValidationError) as context:

            validate_contest_for_closure(contest)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def test_expired_published_contest_can_be_closed(self):

        contest = create_expired_contest()

        self.assertIsNone(
            validate_contest_for_closure(contest),
        )

    def test_open_contest_cannot_be_closed(self):

        self.assert_validation_error(
            create_open_contest(),
            "contest_not_ended",
        )

    def test_upcoming_contest_cannot_be_closed(self):

        self.assert_validation_error(
            create_upcoming_contest(),
            "contest_not_ended",
        )

    def test_draft_contest_cannot_be_closed(self):

        self.assert_validation_error(
            create_contest(),
            "invalid_contest_status",
        )

    def test_closed_contest_fails_initial_validation(self):

        self.assert_validation_error(
            create_closed_contest(),
            "invalid_contest_status",
        )

    def test_completed_contest_cannot_be_closed(self):

        self.assert_validation_error(
            create_completed_contest(),
            "invalid_contest_status",
        )

    def test_canceled_contest_cannot_be_closed(self):

        contest = create_expired_contest(
            status=Contest.Status.CANCELED,
        )

        self.assert_validation_error(
            contest,
            "invalid_contest_status",
        )

    def test_contest_can_be_closed_at_exact_end_time(self):

        contest = create_expired_contest()

        with patch(
            "contests.services.closure.timezone.now",
            return_value=contest.ends_at,
        ):

            self.assertIsNone(
                validate_contest_for_closure(contest),
            )


# =========================================================
# CLOSE CONTEST SERVICE TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class CloseContestTests(TestCase):

    def test_close_expired_contest(self):

        contest = create_expired_contest()

        result = close_contest(
            contest_id=contest.pk,
        )

        contest.refresh_from_db()

        self.assertEqual(
            result.pk,
            contest.pk,
        )

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

    def test_closure_creates_notification_job(self):

        contest = create_expired_contest()

        close_contest(
            contest_id=contest.pk,
        )

        job = Job.objects.get(
            contest=contest,
            job_type=Job.JobType.CLOSURE,
        )

        self.assertEqual(
            job.status,
            Job.Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.processed_count, 0)
        self.assertEqual(job.last_participation_id, 0)

    def test_closure_creates_job_without_participants(self):

        contest = create_expired_contest()

        self.assertFalse(
            contest.participations.exists(),
        )

        close_contest(
            contest_id=contest.pk,
        )

        self.assertTrue(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CLOSURE,
            ).exists(),
        )

    def test_closure_does_not_create_notifications_directly(self):

        contest = create_expired_contest()

        participation = create_eligible_participation(
            contest=contest,
        )

        close_contest(
            contest_id=contest.pk,
        )

        self.assertFalse(
            Notification.objects.filter(
                user=participation.user,
                notification_type="contest_closed",
            ).exists(),
        )

    def test_unknown_contest_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            close_contest(
                contest_id=-1,
            )

        self.assertEqual(
            context.exception.code,
            "contest_not_found",
        )

    def test_open_contest_remains_published(self):

        contest = create_open_contest()

        with self.assertRaises(ValidationError) as context:

            close_contest(
                contest_id=contest.pk,
            )

        self.assertEqual(
            context.exception.code,
            "contest_not_ended",
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

        self.assertFalse(
            contest.notification_jobs.exists(),
        )

    def test_draft_contest_remains_unchanged(self):

        contest = create_contest()

        with self.assertRaises(ValidationError) as context:

            close_contest(
                contest_id=contest.pk,
            )

        self.assertEqual(
            context.exception.code,
            "invalid_contest_status",
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.DRAFT,
        )

        self.assertFalse(
            contest.notification_jobs.exists(),
        )

    def test_completed_contest_remains_unchanged(self):

        contest = create_completed_contest()

        with self.assertRaises(ValidationError) as context:

            close_contest(
                contest_id=contest.pk,
            )

        self.assertEqual(
            context.exception.code,
            "invalid_contest_status",
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertFalse(
            contest.notification_jobs.exists(),
        )

    def test_repeated_closure_is_idempotent(self):

        contest = create_expired_contest()

        close_contest(
            contest_id=contest.pk,
        )

        original_job = Job.objects.get(
            contest=contest,
            job_type=Job.JobType.CLOSURE,
        )

        close_contest(
            contest_id=contest.pk,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CLOSURE,
            ).count(),
            1,
        )

        current_job = Job.objects.get(
            contest=contest,
            job_type=Job.JobType.CLOSURE,
        )

        self.assertEqual(
            current_job.pk,
            original_job.pk,
        )

    def test_missing_closure_job_is_recovered(self):

        contest = create_closed_contest()

        self.assertFalse(
            contest.notification_jobs.exists(),
        )

        close_contest(
            contest_id=contest.pk,
        )

        self.assertTrue(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CLOSURE,
            ).exists(),
        )

    def test_repeated_closure_preserves_job_progress(self):

        contest = create_closed_contest()

        job = create_notification_job(
            contest=contest,
            processed_count=10,
            created_count=8,
            existing_count=2,
            last_participation_id=25,
            attempts=2,
            started_at=timezone.now(),
        )

        close_contest(
            contest_id=contest.pk,
        )

        job.refresh_from_db()

        self.assertEqual(job.processed_count, 10)
        self.assertEqual(job.created_count, 8)
        self.assertEqual(job.existing_count, 2)
        self.assertEqual(job.last_participation_id, 25)
        self.assertEqual(job.attempts, 2)

    def test_repeated_closure_preserves_completed_job(self):

        contest = create_closed_contest()

        job = create_completed_notification_job(
            contest=contest,
        )

        completed_at = job.completed_at

        close_contest(
            contest_id=contest.pk,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(
            job.completed_at,
            completed_at,
        )

    def test_repeated_closure_preserves_failed_job(self):

        contest = create_closed_contest()

        next_attempt_at = (
            timezone.now() + timedelta(minutes=5)
        )

        job = create_notification_job(
            contest=contest,
            status=Job.Status.FAILED,
            attempts=3,
            consecutive_failures=2,
            last_error="Temporary failure",
            next_attempt_at=next_attempt_at,
        )

        close_contest(
            contest_id=contest.pk,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.FAILED,
        )

        self.assertEqual(job.attempts, 3)
        self.assertEqual(job.consecutive_failures, 2)

        self.assertEqual(
            job.last_error,
            "Temporary failure",
        )

        self.assertEqual(
            job.next_attempt_at,
            next_attempt_at,
        )

    def test_job_creation_failure_rolls_back_closure(self):

        contest = create_expired_contest()

        with patch(
            "contests.services.notification_jobs."
            "create_notification_job",
            side_effect=RuntimeError(
                "Simulated job creation failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                close_contest(
                    contest_id=contest.pk,
                )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

        self.assertFalse(
            contest.notification_jobs.exists(),
        )

    def test_closure_can_be_retried_after_failure(self):

        contest = create_expired_contest()

        with patch(
            "contests.services.notification_jobs."
            "create_notification_job",
            side_effect=RuntimeError(
                "Temporary failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                close_contest(
                    contest_id=contest.pk,
                )

        close_contest(
            contest_id=contest.pk,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

        self.assertEqual(
            contest.notification_jobs.count(),
            1,
        )


# =========================================================
# CLOSURE NOTIFICATION BATCH VALIDATION
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ClosureBatchValidationTests(TestCase):

    def setUp(self):

        self.contest = create_closed_contest()

    def assert_batch_error(
        self,
        expected_code,
        **overrides,
    ):

        defaults = {
            "contest_id": self.contest.pk,
            "batch_size": 500,
            "after_participation_id": 0,
        }

        defaults.update(overrides)

        with self.assertRaises(ValidationError) as context:

            process_contest_closure_notifications(
                **defaults,
            )

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def test_non_integer_batch_sizes_are_rejected(self):
        create_eligible_participation(contest=self.contest)
        job = create_notification_job(contest=self.contest)
        original_job = Job.objects.filter(pk=job.pk).values().get()

        for value in (True, False, 1.0, 500.0, "500", None, [], {}):
            with self.subTest(value=value):
                with self.assertNumQueries(0):
                    self.assert_batch_error(
                        "invalid_batch_size", batch_size=value,
                    )

        self.assertFalse(Notification.objects.exists())
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), original_job)

    def test_non_integer_cursors_are_rejected(self):
        create_eligible_participation(contest=self.contest)
        job = create_notification_job(contest=self.contest)
        original_job = Job.objects.filter(pk=job.pk).values().get()

        for value in (True, False, 0.0, 1.0, "0", None, [], {}):
            with self.subTest(value=value):
                with self.assertNumQueries(0):
                    self.assert_batch_error(
                        "invalid_cursor", after_participation_id=value,
                    )

        self.assertFalse(Notification.objects.exists())
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), original_job)

    def test_zero_batch_size_is_rejected(self):

        self.assert_batch_error(
            "invalid_batch_size",
            batch_size=0,
        )

    def test_negative_batch_size_is_rejected(self):

        self.assert_batch_error(
            "invalid_batch_size",
            batch_size=-1,
        )

    def test_batch_size_above_limit_is_rejected(self):

        self.assert_batch_error(
            "invalid_batch_size",
            batch_size=2001,
        )

    def test_minimum_batch_size_is_accepted(self):

        result = process_contest_closure_notifications(
            contest_id=self.contest.pk,
            batch_size=1,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )

    def test_maximum_batch_size_is_accepted(self):

        result = process_contest_closure_notifications(
            contest_id=self.contest.pk,
            batch_size=2000,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )

    def test_negative_cursor_is_rejected(self):

        self.assert_batch_error(
            "invalid_cursor",
            after_participation_id=-1,
        )

    def test_unknown_contest_is_rejected(self):

        self.assert_batch_error(
            "contest_not_found",
            contest_id=-1,
        )

    def test_published_contest_is_rejected(self):

        contest = create_expired_contest()

        self.assert_batch_error(
            "contest_not_closed",
            contest_id=contest.pk,
        )

    def test_draft_contest_is_rejected(self):

        contest = create_contest()

        self.assert_batch_error(
            "contest_not_closed",
            contest_id=contest.pk,
        )

    def test_canceled_contest_is_rejected(self):

        contest = create_expired_contest(
            status=Contest.Status.CANCELED,
        )

        self.assert_batch_error(
            "contest_not_closed",
            contest_id=contest.pk,
        )

    def test_closed_contest_before_end_date_is_rejected(self):

        contest = create_open_contest(
            status=Contest.Status.CLOSED,
        )

        self.assert_batch_error(
            "contest_not_ended",
            contest_id=contest.pk,
        )

    def test_completed_contest_is_accepted(self):

        contest = create_completed_contest()

        result = process_contest_closure_notifications(
            contest_id=contest.pk,
        )

        self.assertEqual(
            result["contest_id"],
            contest.pk,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )


# =========================================================
# CLOSURE NOTIFICATION PROCESSING
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ClosureNotificationTests(TestCase):

    def setUp(self):

        self.contest = create_closed_contest()

    def process(self, **overrides):

        defaults = {
            "contest_id": self.contest.pk,
            "batch_size": 500,
            "after_participation_id": 0,
        }

        defaults.update(overrides)

        return process_contest_closure_notifications(
            **defaults,
        )

    def get_notifications(self):

        return Notification.objects.filter(
            notification_type="contest_closed",
            deduplication_key__startswith=(
                f"contest:{self.contest.pk}:closed:user:"
            ),
        )

    def assert_valid_counters(self, result):

        self.assertEqual(
            result["processed_count"],
            (
                result["created_count"]
                + result["existing_count"]
                + result["skipped_count"]
            ),
        )

    def test_empty_contest_returns_empty_batch(self):

        result = self.process()

        self.assertEqual(
            result,
            {
                "contest_id": self.contest.pk,
                "processed_count": 0,
                "created_count": 0,
                "existing_count": 0,
                "skipped_count": 0,
                "last_participation_id": 0,
                "has_more": False,
            },
        )

    def test_eligible_participant_receives_notification(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        result = self.process()

        self.assertEqual(
            result["created_count"],
            1,
        )

        notification = self.get_notifications().get()

        self.assertEqual(
            notification.user_id,
            participation.user_id,
        )

    def test_ineligible_participant_receives_notification(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        result = self.process()

        self.assertEqual(
            result["created_count"],
            1,
        )

        self.assertTrue(
            self.get_notifications().filter(
                user=participation.user,
            ).exists(),
        )

    def test_inactive_participant_is_excluded(self):

        user = create_user(
            is_active=False,
        )

        create_eligible_participation(
            contest=self.contest,
            user=user,
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertFalse(
            self.get_notifications().exists(),
        )

    def test_participant_without_accepted_rules_is_excluded(self):

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertFalse(
            self.get_notifications().exists(),
        )

    def test_other_contest_participants_are_excluded(self):

        another_contest = create_closed_contest()

        create_eligible_participation(
            contest=another_contest,
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertFalse(
            self.get_notifications().exists(),
        )

    def test_notification_has_correct_deduplication_key(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        self.process()

        notification = self.get_notifications().get()

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.contest.pk}:"
                f"closed:user:{participation.user_id}"
            ),
        )

    def test_notification_has_correct_link(self):

        create_eligible_participation(
            contest=self.contest,
        )

        self.process()

        notification = self.get_notifications().get()

        self.assertEqual(
            notification.link,
            "/my-participations",
        )

    def test_repeated_processing_does_not_duplicate_notifications(self):

        create_eligible_participation(
            contest=self.contest,
        )

        first = self.process()

        second = self.process()

        self.assertEqual(first["created_count"], 1)
        self.assertEqual(first["existing_count"], 0)

        self.assertEqual(second["created_count"], 0)
        self.assertEqual(second["existing_count"], 1)

        self.assertEqual(
            self.get_notifications().count(),
            1,
        )

        self.assert_valid_counters(first)
        self.assert_valid_counters(second)

    def test_existing_and_new_notifications_are_counted(self):

        create_eligible_participation(
            contest=self.contest,
        )

        self.process()

        create_ineligible_participation(
            contest=self.contest,
        )

        result = self.process()

        self.assertEqual(result["processed_count"], 2)
        self.assertEqual(result["created_count"], 1)
        self.assertEqual(result["existing_count"], 1)
        self.assertEqual(result["skipped_count"], 0)

        self.assert_valid_counters(result)

    def test_skipped_notification_is_counted(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        with patch(
            "contests.services.closure."
            "notify_contest_closed",
            return_value=(None, False),
        ):

            result = self.process()

        self.assertEqual(result["processed_count"], 1)
        self.assertEqual(result["created_count"], 0)
        self.assertEqual(result["existing_count"], 0)
        self.assertEqual(result["skipped_count"], 1)

        self.assertEqual(
            result["last_participation_id"],
            participation.pk,
        )

        self.assert_valid_counters(result)

    def test_notification_failure_is_propagated(self):

        create_eligible_participation(
            contest=self.contest,
        )

        with patch(
            "contests.services.closure."
            "notify_contest_closed",
            side_effect=RuntimeError(
                "Simulated notification failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.process()

    def test_processing_does_not_modify_contest_status(self):

        create_eligible_participation(
            contest=self.contest,
        )

        self.process()

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.CLOSED,
        )

    def test_processing_does_not_update_job_counters_directly(self):

        job = create_notification_job(
            contest=self.contest,
        )

        create_eligible_participation(
            contest=self.contest,
        )

        result = self.process()

        job.refresh_from_db()

        self.assertEqual(
            result["processed_count"],
            1,
        )

        self.assertEqual(job.processed_count, 0)
        self.assertEqual(job.created_count, 0)
        self.assertEqual(job.attempts, 0)

        self.assertEqual(
            job.status,
            Job.Status.PENDING,
        )


# =========================================================
# BATCH PAGINATION TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ClosurePaginationTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.contest = create_closed_contest()

        cls.participations = [
            create_eligible_participation(
                contest=cls.contest,
            )
            for _ in range(5)
        ]

    def process(
        self,
        batch_size=2,
        cursor=0,
    ):

        return process_contest_closure_notifications(
            contest_id=self.contest.pk,
            batch_size=batch_size,
            after_participation_id=cursor,
        )

    def get_notifications(self):

        return Notification.objects.filter(
            notification_type="contest_closed",
            deduplication_key__startswith=(
                f"contest:{self.contest.pk}:closed:user:"
            ),
        )

    def test_first_batch_respects_batch_size(self):

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            2,
        )

        self.assertEqual(
            result["created_count"],
            2,
        )

        self.assertTrue(
            result["has_more"],
        )

        self.assertEqual(
            result["last_participation_id"],
            self.participations[1].pk,
        )

    def test_second_batch_starts_after_cursor(self):

        first = self.process()

        second = self.process(
            cursor=first["last_participation_id"],
        )

        self.assertEqual(
            second["processed_count"],
            2,
        )

        self.assertEqual(
            second["created_count"],
            2,
        )

        self.assertEqual(
            second["existing_count"],
            0,
        )

        self.assertEqual(
            second["last_participation_id"],
            self.participations[3].pk,
        )

        self.assertTrue(
            second["has_more"],
        )

    def test_final_batch_has_no_more_participations(self):

        result = self.process(
            cursor=self.participations[3].pk,
        )

        self.assertEqual(
            result["processed_count"],
            1,
        )

        self.assertFalse(
            result["has_more"],
        )

        self.assertEqual(
            result["last_participation_id"],
            self.participations[4].pk,
        )

    def test_exact_batch_size_has_no_more_participations(self):

        result = self.process(
            batch_size=5,
        )

        self.assertEqual(
            result["processed_count"],
            5,
        )

        self.assertFalse(
            result["has_more"],
        )

    def test_cursor_beyond_last_participation_returns_empty_batch(self):

        cursor = self.participations[-1].pk + 100

        result = self.process(
            cursor=cursor,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertEqual(
            result["last_participation_id"],
            cursor,
        )

        self.assertFalse(
            result["has_more"],
        )

    def test_cursor_is_exclusive(self):

        result = self.process(
            batch_size=1,
            cursor=self.participations[0].pk,
        )

        self.assertEqual(
            result["last_participation_id"],
            self.participations[1].pk,
        )

        self.assertTrue(
            self.get_notifications().filter(
                user=self.participations[1].user,
            ).exists(),
        )

        self.assertFalse(
            self.get_notifications().filter(
                user=self.participations[0].user,
            ).exists(),
        )

    def test_all_batches_notify_every_participant_once(self):

        cursor = 0

        total_processed = 0
        total_created = 0
        batch_count = 0

        for _ in range(5):

            result = self.process(
                batch_size=2,
                cursor=cursor,
            )

            total_processed += result["processed_count"]
            total_created += result["created_count"]

            cursor = result["last_participation_id"]

            batch_count += 1

            if not result["has_more"]:
                break

        self.assertFalse(result["has_more"])

        self.assertEqual(batch_count, 3)
        self.assertEqual(total_processed, 5)
        self.assertEqual(total_created, 5)

        self.assertEqual(
            self.get_notifications().count(),
            5,
        )

        self.assertSetEqual(
            set(
                self.get_notifications().values_list(
                    "user_id",
                    flat=True,
                )
            ),
            {
                participation.user_id
                for participation in self.participations
            },
        )

    def test_replaying_batch_counts_existing_notifications(self):

        first = self.process()

        replay = self.process()

        self.assertEqual(first["created_count"], 2)

        self.assertEqual(replay["created_count"], 0)
        self.assertEqual(replay["existing_count"], 2)

        self.assertEqual(
            first["last_participation_id"],
            replay["last_participation_id"],
        )

        self.assertEqual(
            self.get_notifications().count(),
            2,
        )

    def test_filtered_participants_do_not_consume_batch_capacity(self):

        self.participations[0].user.is_active = False

        self.participations[0].user.save(
            update_fields=["is_active"],
        )

        result = self.process(
            batch_size=2,
        )

        self.assertEqual(
            result["processed_count"],
            2,
        )

        self.assertEqual(
            result["last_participation_id"],
            self.participations[2].pk,
        )

        self.assertFalse(
            self.get_notifications().filter(
                user=self.participations[0].user,
            ).exists(),
        )

        self.assertTrue(
            result["has_more"],
        )