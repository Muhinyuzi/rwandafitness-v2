from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from procrastinate.exceptions import AlreadyEnqueued

from contests import tasks

from contests.models import (
    Contest,
    ContestNotificationJob,
    Participation,
    Winner,
)

from contests.services.cancellation import cancel_contest

from contests.services.notifications import (
    notify_contest_canceled,
    notify_contest_participation,
    notify_contest_closed,
    notify_contest_results,
    notify_contest_winner,
    notify_contest_prize_delivered,
    notify_contest_winner_disqualified,
)

from notifications.models import Notification

from .factories import (
    create_admin,
    create_user,
    create_open_contest,
    create_upcoming_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_finalized_contest,
    create_participation,
    create_eligible_participation,
    create_ineligible_participation,
    create_draw,
    create_winner,
    create_confirmed_winner,
    create_published_winner,
    create_delivered_winner,
    create_notification_job,
    create_completed_notification_job,
)


Job = ContestNotificationJob
JobType = Job.JobType
JobStatus = Job.Status

TASK_PATH = "contests.tasks"


# =========================================================
# SHARED TEST CASE
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=True,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class ContestTaskTestCase(TestCase):

    def run_closure(self):

        return tasks.close_expired_contests(
            timestamp=int(timezone.now().timestamp()),
        )

    def run_dispatcher(self):

        return tasks.dispatch_contest_jobs(
            timestamp=int(timezone.now().timestamp()),
        )

    def run_reconciliation(self):

        return tasks.reconcile_individual_notifications(
            timestamp=int(timezone.now().timestamp()),
        )

    def make_winner(
        self,
        factory=create_published_winner,
        *,
        contest=None,
        **overrides,
    ):

        if contest is None:

            contest = create_completed_contest()

        draw = create_draw(
            contest=contest,
        )

        return factory(
            draw=draw,
            **overrides,
        )

    def participation_key(self, participation):

        return (
            f"contest:{participation.contest_id}:"
            f"participation:{participation.pk}"
        )

    def closure_key(self, participation):

        return (
            f"contest:{participation.contest_id}:"
            f"closed:user:{participation.user_id}"
        )

    def results_key(self, participation):

        return (
            f"contest:{participation.contest_id}:"
            f"results:user:{participation.user_id}"
        )

    def winner_key(self, winner, suffix="published"):

        return (
            f"contest:{winner.draw.contest_id}:"
            f"winner:{winner.pk}:{suffix}"
        )

    def assert_notification_exists(self, key):

        self.assertEqual(
            Notification.objects.filter(
                deduplication_key=key,
            ).count(),
            1,
        )

    def assert_notification_missing(self, key):

        self.assertFalse(
            Notification.objects.filter(
                deduplication_key=key,
            ).exists(),
        )

    def disqualify_record(self, winner):

        winner.status = Winner.Status.DISQUALIFIED

        winner.is_published = False

        winner.published_at = None

        winner.save(
            update_fields=[
                "status",
                "is_published",
                "published_at",
            ],
        )

        return winner


# =========================================================
# AUTOMATION FEATURE FLAG
# =========================================================

class AutomationFeatureFlagTests(
    ContestTaskTestCase,
):

    def test_automation_enabled(self):

        self.assertTrue(
            tasks.is_contest_automation_enabled(),
        )

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_automation_disabled(self):

        self.assertFalse(
            tasks.is_contest_automation_enabled(),
        )

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_disabled_enqueue_does_nothing(self):

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=1,
                )
            )

        self.assertIsNone(result)

        configure.assert_not_called()

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_disabled_processing_does_nothing(self):

        job = create_notification_job(
            contest=create_closed_contest(),
        )

        with patch(
            f"{TASK_PATH}.process_notification_job",
        ) as processor:

            tasks.process_contest_notification_job(
                job_id=job.pk,
            )

        processor.assert_not_called()

        job.refresh_from_db()

        self.assertEqual(job.attempts, 0)

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_disabled_closure_does_nothing(self):

        contest = create_expired_contest()

        self.run_closure()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

        self.assertFalse(
            Job.objects.exists(),
        )

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_disabled_dispatcher_does_nothing(self):

        create_closed_contest()

        with patch(
            f"{TASK_PATH}.reconcile_collective_jobs",
        ) as reconcile:

            with patch(
                f"{TASK_PATH}."
                "enqueue_contest_notification_job",
            ) as enqueue:

                self.run_dispatcher()

        reconcile.assert_not_called()

        enqueue.assert_not_called()

        self.assertFalse(
            Job.objects.exists(),
        )

    @override_settings(
        CONTESTS_AUTOMATION_ENABLED=False,
    )
    def test_disabled_reconciliation_does_nothing(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        with patch(
            f"{TASK_PATH}."
            "reconcile_disqualification_notifications",
        ) as disqualification:

            with patch(
                f"{TASK_PATH}."
                "reconcile_collective_notifications",
            ) as collective:

                self.run_reconciliation()

        disqualification.assert_not_called()

        collective.assert_not_called()

        self.assert_notification_missing(
            self.participation_key(participation),
        )


# =========================================================
# ENQUEUE NOTIFICATION JOB
# =========================================================

class EnqueueNotificationJobTests(
    ContestTaskTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest=self.contest,
        )

    def test_enqueue_uses_expected_locks(self):

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            configure.return_value.defer.return_value = 123

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=self.job.pk,
                )
            )

        expected_lock = (
            f"contests:notification-job:{self.job.pk}"
        )

        configure.assert_called_once_with(
            lock=expected_lock,
            queueing_lock=expected_lock,
        )

        configure.return_value.defer.assert_called_once_with(
            job_id=self.job.pk,
        )

        self.assertEqual(result, 123)

    def test_already_enqueued_is_ignored(self):

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            configure.return_value.defer.side_effect = (
                AlreadyEnqueued("Already queued")
            )

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=self.job.pk,
                )
            )

        self.assertIsNone(result)

    def test_missing_job_is_not_enqueued(self):

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=999999,
                )
            )

        configure.assert_not_called()

        self.assertIsNone(result)

    def test_completed_job_is_not_enqueued(self):

        job = create_completed_notification_job(
            contest=create_closed_contest(),
        )

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=job.pk,
                )
            )

        configure.assert_not_called()

        self.assertIsNone(result)

    def test_future_job_is_not_enqueued(self):

        self.job.next_attempt_at = (
            timezone.now()
            + timedelta(minutes=10)
        )

        self.job.save(
            update_fields=["next_attempt_at"],
        )

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            result = (
                tasks.enqueue_contest_notification_job(
                    job_id=self.job.pk,
                )
            )

        configure.assert_not_called()

        self.assertIsNone(result)

    def test_due_failed_job_can_be_enqueued(self):

        self.job.status = JobStatus.FAILED

        self.job.attempts = 1

        self.job.consecutive_failures = 1

        self.job.started_at = timezone.now()

        self.job.next_attempt_at = (
            timezone.now()
            - timedelta(seconds=1)
        )

        self.job.save()

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            tasks.enqueue_contest_notification_job(
                job_id=self.job.pk,
            )

        configure.assert_called_once()

    def test_unexpected_enqueue_error_is_propagated(self):

        with patch.object(
            tasks.process_contest_notification_job,
            "configure",
        ) as configure:

            configure.return_value.defer.side_effect = (
                RuntimeError("Queue unavailable")
            )

            with self.assertRaises(RuntimeError):

                tasks.enqueue_contest_notification_job(
                    job_id=self.job.pk,
                )


# =========================================================
# PROCESS NOTIFICATION JOB TASK
# =========================================================

class ProcessNotificationJobTaskTests(
    ContestTaskTestCase,
):

    def setUp(self):

        self.job = create_notification_job(
            contest=create_closed_contest(),
        )

    def test_missing_job_is_ignored(self):

        with patch(
            f"{TASK_PATH}.process_notification_job",
        ) as processor:

            tasks.process_contest_notification_job(
                job_id=999999,
            )

        processor.assert_not_called()

    def test_pending_job_is_enqueued_again(self):

        result = SimpleNamespace(
            pk=self.job.pk,
            status=JobStatus.PENDING,
        )

        with patch(
            f"{TASK_PATH}.process_notification_job",
            return_value=result,
        ) as processor:

            with patch(
                f"{TASK_PATH}."
                "enqueue_contest_notification_job",
            ) as enqueue:

                tasks.process_contest_notification_job(
                    job_id=self.job.pk,
                )

        processor.assert_called_once_with(
            job_id=self.job.pk,
        )

        enqueue.assert_called_once_with(
            self.job.pk,
        )

    def test_completed_job_is_not_enqueued_again(self):

        result = SimpleNamespace(
            pk=self.job.pk,
            status=JobStatus.COMPLETED,
        )

        with patch(
            f"{TASK_PATH}.process_notification_job",
            return_value=result,
        ):

            with patch(
                f"{TASK_PATH}."
                "enqueue_contest_notification_job",
            ) as enqueue:

                tasks.process_contest_notification_job(
                    job_id=self.job.pk,
                )

        enqueue.assert_not_called()

    def test_failed_job_logs_warning_without_immediate_retry(self):

        result = SimpleNamespace(
            pk=self.job.pk,
            status=JobStatus.FAILED,
            next_attempt_at=(
                timezone.now()
                + timedelta(minutes=1)
            ),
        )

        with patch(
            f"{TASK_PATH}.process_notification_job",
            return_value=result,
        ):

            with patch(
                f"{TASK_PATH}."
                "enqueue_contest_notification_job",
            ) as enqueue:

                with self.assertLogs(
                    TASK_PATH,
                    level="WARNING",
                ) as logs:

                    tasks.process_contest_notification_job(
                        job_id=self.job.pk,
                    )

        enqueue.assert_not_called()

        self.assertTrue(
            any(
                "failed; next attempt" in message
                for message in logs.output
            ),
        )

    def test_real_processing_completes_job(self):

        participation = create_eligible_participation(
            contest=self.job.contest,
        )

        tasks.process_contest_notification_job(
            job_id=self.job.pk,
        )

        self.job.refresh_from_db()

        self.assertEqual(
            self.job.status,
            JobStatus.COMPLETED,
        )

        self.assertEqual(
            self.job.processed_count,
            1,
        )

        self.assert_notification_exists(
            self.closure_key(participation),
        )


# =========================================================
# AUTOMATIC CONTEST CLOSURE
# =========================================================

class AutomaticContestClosureTests(
    ContestTaskTestCase,
):

    def test_expired_published_contest_is_closed(self):

        contest = create_expired_contest()

        self.run_closure()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

        self.assertTrue(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.CLOSURE,
            ).exists(),
        )

    def test_open_contest_is_not_closed(self):

        contest = create_open_contest()

        self.run_closure()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

        self.assertFalse(
            Job.objects.filter(
                contest=contest,
            ).exists(),
        )

    def test_upcoming_contest_is_not_closed(self):

        contest = create_upcoming_contest()

        self.run_closure()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

    def test_non_published_contests_are_ignored(self):

        for status in (
            Contest.Status.DRAFT,
            Contest.Status.CLOSED,
            Contest.Status.COMPLETED,
            Contest.Status.CANCELED,
        ):

            with self.subTest(status=status):

                contest = create_expired_contest()

                contest.status = status

                contest.save(
                    update_fields=["status"],
                )

        with patch(
            f"{TASK_PATH}.close_contest",
        ) as close:

            self.run_closure()

        close.assert_not_called()

    def test_closure_is_idempotent(self):

        contest = create_expired_contest()

        self.run_closure()

        self.run_closure()

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.CLOSURE,
            ).count(),
            1,
        )

    def test_closure_uses_primary_key_order(self):

        now = timezone.now()

        later = create_expired_contest(
            starts_at=now - timedelta(days=10),
            ends_at=now - timedelta(days=1),
        )

        earlier = create_expired_contest(
            starts_at=now - timedelta(days=10),
            ends_at=now - timedelta(days=3),
        )

        with patch(
            f"{TASK_PATH}.close_contest",
        ) as close:

            self.run_closure()

        self.assertEqual(
            [
                call.kwargs["contest_id"]
                for call in close.call_args_list
            ],
            [later.pk, earlier.pk],
        )

    def test_closure_respects_batch_limit(self):

        for _ in range(3):

            create_expired_contest()

        with patch(
            f"{TASK_PATH}.MAX_CONTESTS",
            2,
        ):

            self.run_closure()

        self.assertEqual(
            Contest.objects.filter(
                status=Contest.Status.CLOSED,
            ).count(),
            2,
        )

        self.assertEqual(
            Contest.objects.filter(
                status=Contest.Status.PUBLISHED,
            ).count(),
            1,
        )

    def test_closure_continues_after_failure(self):

        first = create_expired_contest()

        second = create_expired_contest()

        with patch(
            f"{TASK_PATH}.close_contest",
            side_effect=[
                RuntimeError("Closure failure"),
                second,
            ],
        ) as close:

            with self.assertLogs(
                TASK_PATH,
                level="ERROR",
            ):

                self.run_closure()

        self.assertEqual(
            close.call_count,
            2,
        )

        close.assert_any_call(
            contest_id=first.pk,
        )

        close.assert_any_call(
            contest_id=second.pk,
        )


# =========================================================
# COLLECTIVE JOB RECONCILIATION
# =========================================================

class CollectiveJobReconciliationTests(
    ContestTaskTestCase,
):

    def test_missing_closure_job_is_recreated(self):

        contest = create_closed_contest()

        tasks.reconcile_collective_jobs()

        self.assertTrue(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.CLOSURE,
            ).exists(),
        )

    def test_completed_contest_recovers_closure_job(self):

        contest = create_completed_contest()

        tasks.reconcile_collective_jobs()

        self.assertTrue(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.CLOSURE,
            ).exists(),
        )

    def test_finalized_contest_recovers_both_jobs(self):

        contest = create_finalized_contest()

        tasks.reconcile_collective_jobs()

        self.assertEqual(
            set(
                Job.objects.filter(
                    contest=contest,
                ).values_list(
                    "job_type",
                    flat=True,
                )
            ),
            {
                JobType.CLOSURE,
                JobType.RESULTS,
            },
        )

    def test_unfinalized_contest_has_no_results_job(self):

        contest = create_completed_contest()

        tasks.reconcile_collective_jobs()

        self.assertFalse(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.RESULTS,
            ).exists(),
        )

    def test_future_finalization_is_ignored(self):

        contest = create_finalized_contest()

        contest.results_finalized_at = (
            timezone.now()
            + timedelta(days=1)
        )

        contest.save(
            update_fields=["results_finalized_at"],
        )

        tasks.reconcile_collective_jobs()

        self.assertFalse(
            Job.objects.filter(
                contest=contest,
                job_type=JobType.RESULTS,
            ).exists(),
        )

    def test_open_and_expired_published_contests_are_ignored(self):

        create_open_contest()

        create_expired_contest()

        tasks.reconcile_collective_jobs()

        self.assertFalse(
            Job.objects.exists(),
        )

    def test_existing_job_progress_is_preserved(self):

        contest = create_closed_contest()

        job = create_notification_job(
            contest=contest,
            processed_count=10,
            created_count=8,
            existing_count=2,
            last_participation_id=20,
            attempts=3,
        )

        tasks.reconcile_collective_jobs()

        job.refresh_from_db()

        self.assertEqual(
            job.processed_count,
            10,
        )

        self.assertEqual(
            job.last_participation_id,
            20,
        )

        self.assertEqual(
            job.attempts,
            3,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
            ).count(),
            1,
        )

    def test_completed_job_is_not_reset(self):

        contest = create_closed_contest()

        job = create_completed_notification_job(
            contest=contest,
        )

        completed_at = job.completed_at

        tasks.reconcile_collective_jobs()

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            JobStatus.COMPLETED,
        )

        self.assertEqual(
            job.completed_at,
            completed_at,
        )

    def test_reconciliation_is_idempotent(self):

        contest = create_finalized_contest()

        tasks.reconcile_collective_jobs()

        tasks.reconcile_collective_jobs()

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
            ).count(),
            2,
        )

    def test_reconciliation_respects_batch_limit(self):

        for _ in range(3):

            create_closed_contest()

        with patch(
            f"{TASK_PATH}.MAX_CONTESTS",
            2,
        ):

            tasks.reconcile_collective_jobs()

        self.assertEqual(
            Job.objects.count(),
            2,
        )

    def test_existing_jobs_do_not_consume_missing_job_limit(self):

        for _ in range(3):

            create_completed_notification_job(
                contest=create_closed_contest(),
            )

        missing = create_closed_contest()

        with patch(
            f"{TASK_PATH}.MAX_CONTESTS",
            1,
        ):

            tasks.reconcile_collective_jobs()

        self.assertTrue(
            Job.objects.filter(
                contest=missing,
                job_type=JobType.CLOSURE,
            ).exists(),
        )

    def test_reconciliation_continues_after_failure(self):

        create_closed_contest()

        create_closed_contest()

        with patch(
            f"{TASK_PATH}.create_notification_job",
            side_effect=[
                RuntimeError("Job creation failed"),
                None,
            ],
        ) as create:

            with self.assertLogs(
                TASK_PATH,
                level="ERROR",
            ):

                tasks.reconcile_collective_jobs()

        self.assertEqual(
            create.call_count,
            2,
        )


# =========================================================
# NOTIFICATION KEY EXPRESSIONS
# =========================================================

class NotificationKeyExpressionTests(
    ContestTaskTestCase,
):

    def test_participation_key_expression(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        result = (
            Participation.objects
            .filter(pk=participation.pk)
            .annotate(
                expected_key=tasks.build_notification_key(
                    contest_path="contest_id",
                    suffix_prefix=":participation:",
                ),
            )
            .values_list(
                "expected_key",
                flat=True,
            )
            .get()
        )

        self.assertEqual(
            result,
            self.participation_key(participation),
        )

    def test_closure_key_uses_user_id(self):

        participation = create_eligible_participation(
            contest=create_closed_contest(),
        )

        result = (
            Participation.objects
            .filter(pk=participation.pk)
            .annotate(
                expected_key=tasks.build_notification_key(
                    contest_path="contest_id",
                    suffix_prefix=":closed:user:",
                    identifier_path="user_id",
                ),
            )
            .values_list(
                "expected_key",
                flat=True,
            )
            .get()
        )

        self.assertEqual(
            result,
            self.closure_key(participation),
        )

    def test_winner_key_uses_related_contest(self):

        winner = self.make_winner()

        result = (
            Winner.objects
            .filter(pk=winner.pk)
            .annotate(
                expected_key=tasks.build_notification_key(
                    contest_path="draw__contest_id",
                    suffix_prefix=":winner:",
                    suffix=":published",
                ),
            )
            .values_list(
                "expected_key",
                flat=True,
            )
            .get()
        )

        self.assertEqual(
            result,
            self.winner_key(winner),
        )

    def test_missing_notification_ids_excludes_existing(self):

        contest = create_open_contest()

        existing = create_eligible_participation(
            contest=contest,
        )

        missing = create_eligible_participation(
            contest=contest,
        )

        notify_contest_participation(
            participation=existing,
        )

        result = tasks.missing_notification_ids(
            Participation.objects.filter(
                contest=contest,
            ),
            scope=tasks.Scope.PARTICIPATION,
            contest_path="contest_id",
            suffix_prefix=":participation:",
        )

        self.assertEqual(
            result,
            [missing.pk],
        )

    def test_missing_notification_ids_respects_limit(self):

        contest = create_open_contest()

        participations = [
            create_eligible_participation(
                contest=contest,
            )
            for _ in range(3)
        ]

        with patch(
            f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE",
            2,
        ):

            result = tasks.missing_notification_ids(
                Participation.objects.filter(
                    contest=contest,
                ),
                scope=tasks.Scope.PARTICIPATION,
                contest_path="contest_id",
                suffix_prefix=":participation:",
            )

        self.assertEqual(
            result,
            [
                participations[0].pk,
                participations[1].pk,
            ],
        )

    def test_existing_notifications_do_not_consume_batch_limit(self):

        contest = create_open_contest()

        for _ in range(3):

            participation = create_eligible_participation(
                contest=contest,
            )

            notify_contest_participation(
                participation=participation,
            )

        missing = create_eligible_participation(
            contest=contest,
        )

        with patch(
            f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE",
            1,
        ):

            result = tasks.missing_notification_ids(
                Participation.objects.filter(
                    contest=contest,
                ),
                scope=tasks.Scope.PARTICIPATION,
                contest_path="contest_id",
                suffix_prefix=":participation:",
            )

        self.assertEqual(
            result,
            [missing.pk],
        )


# =========================================================
# PARTICIPATION NOTIFICATION RECONCILIATION
# =========================================================

class ParticipationReconciliationTests(
    ContestTaskTestCase,
):

    def test_missing_participation_notification_is_recreated(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.participation_key(participation),
        )

    def test_existing_notification_is_not_duplicated(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        original, _ = notify_contest_participation(
            participation=participation,
        )

        self.run_reconciliation()

        self.run_reconciliation()

        self.assert_notification_exists(
            self.participation_key(participation),
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=original.pk,
            ).exists(),
        )

    def test_ineligible_participant_is_included(self):

        participation = create_ineligible_participation(
            contest=create_open_contest(),
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.participation_key(participation),
        )

    def test_inactive_participant_is_excluded(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
            user=create_user(is_active=False),
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.participation_key(participation),
        )

    def test_reactivated_participant_recovers_notification(self):

        user = create_user(
            is_active=False,
        )

        participation = create_eligible_participation(
            contest=create_open_contest(),
            user=user,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.participation_key(participation),
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.participation_key(participation),
        )

    def test_unaccepted_rules_are_excluded(self):

        participation = create_participation(
            contest=create_open_contest(),
            accepted_rules=False,
            is_eligible=False,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.participation_key(participation),
        )

    def test_existing_read_notification_is_preserved(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        notification, _ = notify_contest_participation(
            participation=participation,
        )

        notification.is_read = True

        notification.read_at = timezone.now()

        notification.save(
            update_fields=[
                "is_read",
                "read_at",
            ],
        )

        read_at = notification.read_at

        self.run_reconciliation()

        notification.refresh_from_db()

        self.assertTrue(notification.is_read)

        self.assertEqual(
            notification.read_at,
            read_at,
        )

    def test_multiple_reconciliation_cycles_process_remaining_records(self):

        contest = create_open_contest()

        participations = [
            create_eligible_participation(
                contest=contest,
            )
            for _ in range(3)
        ]

        with patch(
            f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE",
            2,
        ):

            self.run_reconciliation()

            self.assertEqual(
                Notification.objects.filter(
                    notification_type="contest_participation",
                ).count(),
                2,
            )

            self.run_reconciliation()

        for participation in participations:

            self.assert_notification_exists(
                self.participation_key(participation),
            )


# =========================================================
# WINNER PUBLICATION RECONCILIATION
# =========================================================

class WinnerPublicationReconciliationTests(
    ContestTaskTestCase,
):

    def test_missing_winner_notification_is_recreated(self):

        winner = self.make_winner()

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(winner),
        )

    def test_existing_winner_notification_is_not_duplicated(self):

        winner = self.make_winner()

        notify_contest_winner(
            winner=winner,
        )

        self.run_reconciliation()

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(winner),
        )

    def test_selected_winner_is_not_notified(self):

        winner = self.make_winner(
            factory=create_winner,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_unpublished_confirmed_winner_is_not_notified(self):

        winner = self.make_winner(
            factory=create_confirmed_winner,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_future_publication_is_ignored(self):

        winner = self.make_winner(
            published_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_missing_publication_date_is_ignored(self):

        winner = self.make_winner(
            published_at=None,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_inactive_winner_is_excluded(self):

        winner = self.make_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_reactivated_winner_recovers_notification(self):

        winner = self.make_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(winner),
        )

    def test_ineligible_winner_is_excluded(self):

        winner = self.make_winner()

        Participation.objects.filter(
            pk=winner.participation_id,
        ).update(
            is_eligible=False,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_winner_without_rules_acceptance_is_excluded(self):

        winner = self.make_winner()

        Participation.objects.filter(
            pk=winner.participation_id,
        ).update(
            accepted_rules=False,
            is_eligible=False,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_non_completed_contest_is_excluded(self):

        winner = self.make_winner(
            contest=create_closed_contest(),
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_inconsistent_participation_contest_is_excluded(self):

        winner = self.make_winner()

        Participation.objects.filter(
            pk=winner.participation_id,
        ).update(
            contest=create_completed_contest(),
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )

    def test_inconsistent_prize_contest_is_excluded(self):

        winner = self.make_winner()

        prize = winner.prize

        prize.contest = create_completed_contest()

        prize.save(
            update_fields=["contest"],
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(winner),
        )


# =========================================================
# PRIZE DELIVERY RECONCILIATION
# =========================================================

class PrizeDeliveryReconciliationTests(
    ContestTaskTestCase,
):

    def test_delivered_winner_recovers_both_notifications(self):

        winner = self.make_winner(
            factory=create_delivered_winner,
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "published",
            ),
        )

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "delivered",
            ),
        )

    def test_delivery_notification_is_not_duplicated(self):

        winner = self.make_winner(
            factory=create_delivered_winner,
        )

        notify_contest_winner(
            winner=winner,
        )

        notify_contest_prize_delivered(
            winner=winner,
        )

        self.run_reconciliation()

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "delivered",
            ),
        )

    def test_unpublished_delivery_is_not_revealed(self):

        winner = self.make_winner(
            factory=create_delivered_winner,
            is_published=False,
            published_at=None,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "published",
            ),
        )

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "delivered",
            ),
        )

    def test_confirmed_winner_has_no_delivery_notification(self):

        winner = self.make_winner()

        self.run_reconciliation()

        self.assert_notification_exists(
            self.winner_key(winner),
        )

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "delivered",
            ),
        )

    def test_future_delivery_date_is_ignored(self):

        winner = self.make_winner(
            factory=create_delivered_winner,
            delivered_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "delivered",
            ),
        )

    def test_missing_delivery_date_is_ignored(self):

        winner = self.make_winner(
            factory=create_delivered_winner,
            delivered_at=None,
        )

        self.run_reconciliation()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "delivered",
            ),
        )


# =========================================================
# DISQUALIFICATION RECONCILIATION
# =========================================================

class DisqualificationReconciliationTests(
    ContestTaskTestCase,
):

    def make_disqualified_winner(
        self,
        *,
        original_notification=True,
    ):

        winner = self.make_winner()

        if original_notification:

            notify_contest_winner(
                winner=winner,
            )

        return self.disqualify_record(
            winner,
        )

    def test_missing_corrective_notification_is_recreated(self):

        winner = self.make_disqualified_winner()

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_original_winner_notification_is_preserved(self):

        winner = self.make_disqualified_winner()

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "published",
            ),
        )

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_no_correction_without_original_notification(self):

        winner = self.make_disqualified_winner(
            original_notification=False,
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_existing_correction_is_not_duplicated(self):

        winner = self.make_disqualified_winner()

        notify_contest_winner_disqualified(
            winner=winner,
        )

        tasks.reconcile_disqualification_notifications()

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_ineligible_disqualified_winner_is_included(self):

        winner = self.make_disqualified_winner()

        Participation.objects.filter(
            pk=winner.participation_id,
        ).update(
            is_eligible=False,
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_loss_of_rules_acceptance_does_not_prevent_correction(self):

        winner = self.make_disqualified_winner()

        Participation.objects.filter(
            pk=winner.participation_id,
        ).update(
            accepted_rules=False,
            is_eligible=False,
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_inactive_disqualified_winner_is_excluded(self):

        winner = self.make_disqualified_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_reactivated_disqualified_winner_recovers_correction(self):

        winner = self.make_disqualified_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_exists(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_still_published_disqualified_winner_is_excluded(self):

        winner = self.make_disqualified_winner()

        Winner.objects.filter(
            pk=winner.pk,
        ).update(
            is_published=True,
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_disqualified_winner_with_delivery_date_is_excluded(self):

        winner = self.make_disqualified_winner()

        Winner.objects.filter(
            pk=winner.pk,
        ).update(
            delivered_at=timezone.now(),
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_original_notification_must_belong_to_correct_user(self):

        winner = self.make_disqualified_winner()

        Notification.objects.filter(
            deduplication_key=self.winner_key(winner),
        ).update(
            user=create_user(),
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )

    def test_original_notification_must_have_correct_type(self):

        winner = self.make_disqualified_winner()

        Notification.objects.filter(
            deduplication_key=self.winner_key(winner),
        ).update(
            notification_type="system",
        )

        tasks.reconcile_disqualification_notifications()

        self.assert_notification_missing(
            self.winner_key(
                winner,
                "disqualified",
            ),
        )


# =========================================================
# COLLECTIVE NOTIFICATION REPAIR
# =========================================================

class CollectiveNotificationRepairTests(
    ContestTaskTestCase,
):

    def test_missing_closure_notification_is_recreated(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
            job_type=JobType.CLOSURE,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_exists(
            self.closure_key(participation),
        )

    def test_missing_results_notification_is_recreated(self):

        contest = create_finalized_contest()

        create_completed_notification_job(
            contest=contest,
            job_type=JobType.RESULTS,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.RESULTS,
        )

        self.assert_notification_exists(
            self.results_key(participation),
        )

    def test_missing_job_prevents_collective_repair(self):

        participation = create_eligible_participation(
            contest=create_closed_contest(),
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_pending_job_prevents_collective_repair(self):

        contest = create_closed_contest()

        create_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_processing_job_prevents_collective_repair(self):

        for status in (
            JobStatus.PROCESSING,
        ):

            with self.subTest(status=status):

                contest = create_closed_contest()

                create_notification_job(
                    contest=contest,
                    status=status,
                    started_at=timezone.now(),
                    attempts=1,
                )

                participation = create_eligible_participation(
                    contest=contest,
                )

                tasks.send_missing_collective_notification(
                    participation_id=participation.pk,
                    job_type=JobType.CLOSURE,
                )

                self.assert_notification_missing(
                    self.closure_key(participation),
                )

    def test_unfinalized_results_prevent_repair(self):

        contest = create_completed_contest()

        create_completed_notification_job(
            contest=contest,
            job_type=JobType.RESULTS,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.RESULTS,
        )

        self.assert_notification_missing(
            self.results_key(participation),
        )

    def test_open_contest_prevents_closure_repair(self):

        contest = create_open_contest()

        create_completed_notification_job(
            contest=contest,
            job_type=JobType.CLOSURE,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_inactive_user_prevents_repair(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
            user=create_user(is_active=False),
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_unaccepted_rules_prevent_repair(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_participation(
            contest=contest,
            accepted_rules=False,
            is_eligible=False,
        )

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_missing_participation_is_ignored(self):

        tasks.send_missing_collective_notification(
            participation_id=999999,
            job_type=JobType.CLOSURE,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

    def test_invalid_job_type_is_logged(self):

        with self.assertLogs(
            TASK_PATH,
            level="ERROR",
        ):

            tasks.send_missing_collective_notification(
                participation_id=999999,
                job_type="invalid",
            )

        self.assertFalse(
            Notification.objects.exists(),
        )

    def test_collective_repair_is_idempotent(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        for _ in range(2):

            tasks.send_missing_collective_notification(
                participation_id=participation.pk,
                job_type=JobType.CLOSURE,
            )

        self.assert_notification_exists(
            self.closure_key(participation),
        )

    def test_repair_does_not_modify_completed_job_progress(self):

        contest = create_closed_contest()

        job = create_completed_notification_job(
            contest=contest,
            processed_count=10,
            created_count=8,
            existing_count=2,
            last_participation_id=20,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        original_completed_at = job.completed_at

        tasks.send_missing_collective_notification(
            participation_id=participation.pk,
            job_type=JobType.CLOSURE,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.processed_count,
            10,
        )

        self.assertEqual(
            job.created_count,
            8,
        )

        self.assertEqual(
            job.existing_count,
            2,
        )

        self.assertEqual(
            job.last_participation_id,
            20,
        )

        self.assertEqual(
            job.completed_at,
            original_completed_at,
        )

        self.assertEqual(
            job.status,
            JobStatus.COMPLETED,
        )

    def test_notification_failure_rolls_back_repair(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        def failing_notification(**kwargs):

            notify_contest_closed(**kwargs)

            raise RuntimeError(
                "Simulated repair failure",
            )

        with patch(
            f"{TASK_PATH}.notify_contest_closed",
            side_effect=failing_notification,
        ):

            with self.assertLogs(
                TASK_PATH,
                level="ERROR",
            ):

                tasks.send_missing_collective_notification(
                    participation_id=participation.pk,
                    job_type=JobType.CLOSURE,
                )

        self.assert_notification_missing(
            self.closure_key(participation),
        )

    def test_successful_repair_schedules_commit_callback(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            tasks.send_missing_collective_notification(
                participation_id=participation.pk,
                job_type=JobType.CLOSURE,
            )

        self.assertEqual(
            len(callbacks),
            1,
        )


# =========================================================
# COLLECTIVE RECONCILIATION QUERYSETS
# =========================================================

class CollectiveReconciliationTests(
    ContestTaskTestCase,
):

    def test_completed_closure_job_recovers_notifications(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_exists(
            self.closure_key(participation),
        )

    def test_completed_results_job_recovers_notifications(self):

        contest = create_finalized_contest()

        create_completed_notification_job(
            contest=contest,
            job_type=JobType.RESULTS,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_exists(
            self.results_key(participation),
        )

    def test_pending_jobs_are_excluded(self):

        contest = create_finalized_contest()

        create_notification_job(
            contest=contest,
            job_type=JobType.CLOSURE,
        )

        create_notification_job(
            contest=contest,
            job_type=JobType.RESULTS,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_missing(
            self.closure_key(participation),
        )

        self.assert_notification_missing(
            self.results_key(participation),
        )

    def test_both_collective_notifications_are_recovered(self):

        contest = create_finalized_contest()

        for job_type in (
            JobType.CLOSURE,
            JobType.RESULTS,
        ):

            create_completed_notification_job(
                contest=contest,
                job_type=job_type,
            )

        participation = create_eligible_participation(
            contest=contest,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_exists(
            self.closure_key(participation),
        )

        self.assert_notification_exists(
            self.results_key(participation),
        )

    def test_ineligible_participant_receives_collective_notifications(self):

        contest = create_finalized_contest()

        for job_type in (
            JobType.CLOSURE,
            JobType.RESULTS,
        ):

            create_completed_notification_job(
                contest=contest,
                job_type=job_type,
            )

        participation = create_ineligible_participation(
            contest=contest,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_exists(
            self.closure_key(participation),
        )

        self.assert_notification_exists(
            self.results_key(participation),
        )

    def test_reactivated_user_recovers_collective_notifications(self):

        contest = create_finalized_contest()

        for job_type in (
            JobType.CLOSURE,
            JobType.RESULTS,
        ):

            create_completed_notification_job(
                contest=contest,
                job_type=job_type,
            )

        user = create_user(
            is_active=False,
        )

        participation = create_eligible_participation(
            contest=contest,
            user=user,
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_missing(
            self.closure_key(participation),
        )

        self.assert_notification_missing(
            self.results_key(participation),
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        tasks.reconcile_collective_notifications()

        self.assert_notification_exists(
            self.closure_key(participation),
        )

        self.assert_notification_exists(
            self.results_key(participation),
        )

    def test_existing_collective_notifications_are_not_reprocessed(self):

        contest = create_finalized_contest()

        for job_type in (
            JobType.CLOSURE,
            JobType.RESULTS,
        ):

            create_completed_notification_job(
                contest=contest,
                job_type=job_type,
            )

        participation = create_eligible_participation(
            contest=contest,
        )

        notify_contest_closed(
            participation=participation,
        )

        notify_contest_results(
            participation=participation,
        )

        with patch(
            f"{TASK_PATH}."
            "send_missing_collective_notification",
        ) as repair:

            tasks.reconcile_collective_notifications()

        repair.assert_not_called()

    def test_collective_reconciliation_respects_batch_limit(self):

        contest = create_closed_contest()

        create_completed_notification_job(
            contest=contest,
        )

        for _ in range(3):

            create_eligible_participation(
                contest=contest,
            )

        with patch(
            f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE",
            2,
        ):

            tasks.reconcile_collective_notifications()

            self.assertEqual(
                Notification.objects.filter(
                    notification_type="contest_closed",
                ).count(),
                2,
            )

            tasks.reconcile_collective_notifications()

        self.assertEqual(
            Notification.objects.filter(
                notification_type="contest_closed",
            ).count(),
            3,
        )


# =========================================================
# NOTIFICATION JOB DISPATCHER
# =========================================================

class ContestJobDispatcherTests(
    ContestTaskTestCase,
):

    def test_dispatcher_enqueues_due_job(self):

        job = create_notification_job(
            contest=create_closed_contest(),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        enqueue.assert_called_once_with(
            job_id=job.pk,
        )

    def test_dispatcher_recovers_missing_job_before_enqueue(self):

        contest = create_closed_contest()

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        job = Job.objects.get(
            contest=contest,
            job_type=JobType.CLOSURE,
        )

        enqueue.assert_called_once_with(
            job_id=job.pk,
        )

    def test_dispatcher_ignores_completed_jobs(self):

        create_completed_notification_job(
            contest=create_closed_contest(),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        enqueue.assert_not_called()

    def test_dispatcher_ignores_future_jobs(self):

        create_notification_job(
            contest=create_closed_contest(),
            next_attempt_at=(
                timezone.now()
                + timedelta(minutes=10)
            ),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        enqueue.assert_not_called()

    def test_dispatcher_respects_maximum_jobs(self):

        for _ in range(3):

            create_notification_job(
                contest=create_closed_contest(),
            )

        with patch(
            f"{TASK_PATH}.MAX_JOBS",
            2,
        ):

            with patch(
                f"{TASK_PATH}."
                "enqueue_contest_notification_job",
            ) as enqueue:

                self.run_dispatcher()

        self.assertEqual(
            enqueue.call_count,
            2,
        )

    def test_dispatcher_uses_primary_key_order(self):

        now = timezone.now()

        later = create_notification_job(
            contest=create_closed_contest(),
            next_attempt_at=(
                now - timedelta(minutes=1)
            ),
        )

        earlier = create_notification_job(
            contest=create_closed_contest(),
            next_attempt_at=(
                now - timedelta(minutes=5)
            ),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        self.assertEqual(
            [
                call.kwargs["job_id"]
                for call in enqueue.call_args_list
            ],
            [
                later.pk,
                earlier.pk,
            ],
        )

    def test_dispatcher_continues_after_enqueue_failure(self):

        create_notification_job(
            contest=create_closed_contest(),
        )

        create_notification_job(
            contest=create_closed_contest(),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
            side_effect=[
                RuntimeError("Queue unavailable"),
                123,
            ],
        ) as enqueue:

            with self.assertLogs(
                TASK_PATH,
                level="ERROR",
            ):

                self.run_dispatcher()

        self.assertEqual(
            enqueue.call_count,
            2,
        )

    def test_dispatcher_recovers_due_processing_job(self):

        job = create_notification_job(
            contest=create_closed_contest(),
            status=JobStatus.PROCESSING,
            attempts=1,
            started_at=timezone.now(),
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        enqueue.assert_called_once_with(
            job_id=job.pk,
        )


# =========================================================
# COMPLETE RECONCILIATION CYCLE
# =========================================================

class CompleteReconciliationCycleTests(
    ContestTaskTestCase,
):

    def test_all_notification_types_are_recovered(self):

        contest = create_finalized_contest()

        for job_type in (
            JobType.CLOSURE,
            JobType.RESULTS,
        ):

            create_completed_notification_job(
                contest=contest,
                job_type=job_type,
            )

        winner = self.make_winner(
            factory=create_delivered_winner,
            contest=contest,
        )

        participation = winner.participation

        disqualified = self.make_winner()

        notify_contest_winner(
            winner=disqualified,
        )

        self.disqualify_record(
            disqualified,
        )

        self.run_reconciliation()

        expected_keys = [
            self.participation_key(participation),
            self.closure_key(participation),
            self.results_key(participation),
            self.winner_key(winner, "published"),
            self.winner_key(winner, "delivered"),
            self.winner_key(
                disqualified,
                "disqualified",
            ),
        ]

        for key in expected_keys:

            with self.subTest(key=key):

                self.assert_notification_exists(
                    key,
                )

        original_count = (
            Notification.objects.count()
        )

        self.run_reconciliation()

        self.assertEqual(
            Notification.objects.count(),
            original_count,
        )

    def test_reconciliation_invokes_collective_and_disqualification(self):

        with patch(
            f"{TASK_PATH}."
            "reconcile_disqualification_notifications",
        ) as disqualification:

            with patch(
                f"{TASK_PATH}."
                "reconcile_collective_notifications",
            ) as collective:

                self.run_reconciliation()

        disqualification.assert_called_once_with()

        collective.assert_called_once_with()

    def test_closure_dispatch_and_processing_work_together(self):

        contest = create_expired_contest()

        participation = create_eligible_participation(
            contest=contest,
        )

        self.run_closure()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

        job = Job.objects.get(
            contest=contest,
            job_type=JobType.CLOSURE,
        )

        with patch(
            f"{TASK_PATH}."
            "enqueue_contest_notification_job",
        ) as enqueue:

            self.run_dispatcher()

        enqueue.assert_called_once_with(
            job_id=job.pk,
        )

        tasks.process_contest_notification_job(
            job_id=job.pk,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            JobStatus.COMPLETED,
        )

        self.assert_notification_exists(
            self.closure_key(participation),
        )

        self.run_reconciliation()

        self.assert_notification_exists(
            self.participation_key(participation),
        )

        self.assert_notification_exists(
            self.closure_key(participation),
        )

        self.assertEqual(
            Notification.objects.filter(
                user_id=participation.user_id,
            ).count(),
            2,
        )

class TemporalReconciliationTests(ContestTaskTestCase):
    def test_invalid_publications_do_not_consume_batch_limit(self):
        contest = create_completed_contest()
        invalid = [
            self.make_winner(contest=contest, published_at=value)
            for value in (None, contest.ends_at - timedelta(seconds=1),
                          timezone.now() + timedelta(days=1))
        ]
        valid = self.make_winner(contest=contest)
        with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 1):
            self.run_reconciliation()
        for winner in invalid:
            self.assert_notification_missing(self.winner_key(winner))
        self.assert_notification_exists(self.winner_key(valid))

    def test_invalid_deliveries_do_not_consume_batch_limit(self):
        contest = create_completed_contest()
        invalid = [
            self.make_winner(factory=create_delivered_winner,
                             contest=contest, delivered_at=value)
            for value in (None, contest.ends_at - timedelta(seconds=1),
                          timezone.now() + timedelta(days=1))
        ]
        valid = self.make_winner(factory=create_delivered_winner, contest=contest)
        with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 1):
            self.run_reconciliation()
        for winner in invalid:
            for suffix in ("published", "delivered"):
                self.assert_notification_missing(self.winner_key(winner, suffix))
        for suffix in ("published", "delivered"):
            self.assert_notification_exists(self.winner_key(valid, suffix))

    def test_invalid_publication_blocks_delivery_reconciliation(self):
        contest = create_completed_contest()
        for value in (None, contest.ends_at - timedelta(seconds=1),
                      timezone.now() + timedelta(days=1)):
            with self.subTest(value=value):
                winner = self.make_winner(factory=create_delivered_winner,
                                          contest=contest, published_at=value)
                self.run_reconciliation()
                for suffix in ("published", "delivered"):
                    self.assert_notification_missing(self.winner_key(winner, suffix))

    def test_exact_closure_boundary_recovers_both_notifications(self):
        contest = create_completed_contest()
        winner = self.make_winner(factory=create_delivered_winner, contest=contest,
                                  published_at=contest.ends_at, delivered_at=contest.ends_at)
        self.run_reconciliation()
        for suffix in ("published", "delivered"):
            self.assert_notification_exists(self.winner_key(winner, suffix))

    def test_delivery_before_publication_recovers_both_notifications(self):
        contest = create_completed_contest()
        winner = self.make_winner(factory=create_delivered_winner, contest=contest,
                                  delivered_at=contest.ends_at, published_at=timezone.now())
        self.run_reconciliation()
        for suffix in ("published", "delivered"):
            self.assert_notification_exists(self.winner_key(winner, suffix))

    def test_future_finalization_does_not_consume_results_batch(self):
        invalid = create_finalized_contest()
        invalid.results_finalized_at = timezone.now() + timedelta(days=1)
        invalid.save(update_fields=["results_finalized_at"])
        valid = create_finalized_contest()
        for contest in (invalid, valid):
            create_completed_notification_job(contest=contest, job_type=JobType.RESULTS)
        first = create_eligible_participation(contest=invalid)
        second = create_eligible_participation(contest=valid)
        with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 1):
            tasks.reconcile_collective_notifications()
        self.assert_notification_missing(self.results_key(first))
        self.assert_notification_exists(self.results_key(second))

    def test_exact_closure_boundary_recovers_results_job_and_notification(self):
        contest = create_finalized_contest()
        contest.results_finalized_at = contest.ends_at
        contest.save(update_fields=["results_finalized_at"])
        tasks.reconcile_collective_jobs()
        job = Job.objects.get(contest=contest, job_type=JobType.RESULTS)
        participation = create_eligible_participation(contest=contest)
        tasks.process_contest_notification_job(job_id=job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.COMPLETED)
        self.assert_notification_exists(self.results_key(participation))



# =========================================================
# FAILED COLLECTIVE JOB RECOVERY
# =========================================================

class FailedCollectiveJobRecoveryTests(ContestTaskTestCase):

    def make_failed_job(self, job_type):
        contest = (
            create_closed_contest()
            if job_type == JobType.CLOSURE
            else create_finalized_contest()
        )
        return create_notification_job(
            contest=contest,
            job_type=job_type,
            status=JobStatus.FAILED,
            attempts=1,
            consecutive_failures=1,
            started_at=timezone.now(),
            next_attempt_at=timezone.now() + timedelta(minutes=10),
            last_error="RuntimeError",
        )

    def assert_failed_job_recovery(self, job_type, key):
        job = self.make_failed_job(job_type)
        participation = create_eligible_participation(contest=job.contest)
        before = Job.objects.filter(pk=job.pk).values().get()
        tasks.reconcile_collective_notifications()
        self.assert_notification_exists(key(participation))
        original = Notification.objects.get(deduplication_key=key(participation))
        tasks.reconcile_collective_notifications()
        self.assert_notification_exists(key(participation))
        self.assertEqual(Notification.objects.get(deduplication_key=key(participation)).pk, original.pk)
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), before)

    def test_failed_closure_job_recovers_without_changing_progress(self):
        self.assert_failed_job_recovery(JobType.CLOSURE, self.closure_key)

    def test_failed_results_job_recovers_without_changing_progress(self):
        self.assert_failed_job_recovery(JobType.RESULTS, self.results_key)

    def assert_failure_isolation_and_retry(self, job_type, key, module, notifier):
        contest = (create_closed_contest() if job_type == JobType.CLOSURE
                   else create_finalized_contest())
        job = create_notification_job(contest=contest, job_type=job_type)
        first, second, third = [create_eligible_participation(contest=contest) for _ in range(3)]
        def failing_notification(*, participation):
            result = notifier(participation=participation)
            if participation.pk == first.pk:
                raise RuntimeError("Persistent participant failure")
            return result

        name = notifier.__name__
        with patch(f"contests.services.{module}.{name}", side_effect=failing_notification):
            with self.assertLogs("contests.services.notification_jobs", level="ERROR"):
                tasks.process_notification_job(job_id=job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertEqual(job.processed_count, 0)
        for participant in (first, second, third):
            self.assert_notification_missing(key(participant))
        before = Job.objects.filter(pk=job.pk).values().get()
        with patch(f"{TASK_PATH}.{name}", side_effect=failing_notification):
            with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 1):
                with self.assertLogs(TASK_PATH, level="ERROR"):
                    tasks.reconcile_collective_notifications()
                tasks.reconcile_collective_notifications()
                tasks.reconcile_collective_notifications()
        self.assert_notification_missing(key(first))
        for participant in (second, third):
            self.assert_notification_exists(key(participant))
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), before)
        Job.objects.filter(pk=job.pk).update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        tasks.process_notification_job(job_id=job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.COMPLETED)
        self.assertEqual(job.processed_count, 3)
        self.assertEqual(job.created_count, 1)
        self.assertEqual(job.existing_count, 2)
        self.assertEqual(job.skipped_count, 0)
        self.assertEqual(job.last_participation_id, third.pk)
        self.assertEqual(job.consecutive_failures, 0)
        self.assertEqual(job.last_error, "")
        for participant in (first, second, third):
            self.assert_notification_exists(key(participant))

    def test_closure_failure_does_not_block_other_participants(self):
        self.assert_failure_isolation_and_retry(
            JobType.CLOSURE, self.closure_key, "closure", notify_contest_closed,
        )

    def test_results_failure_does_not_block_other_participants(self):
        self.assert_failure_isolation_and_retry(
            JobType.RESULTS, self.results_key, "results", notify_contest_results,
        )


# =========================================================
# CANCELLATION TASKS AND RECONCILIATION
# =========================================================

class CancellationTaskTests(ContestTaskTestCase):

    def make_canceled_contest(self, contest=None):
        if contest is None:
            contest = create_open_contest()
        return cancel_contest(
            contest_id=contest.pk,
            operator=create_admin(),
            reason="Internal test reason",
        )

    def cancellation_key(self, participation):
        return (
            f"contest:{participation.contest_id}:"
            f"canceled:user:{participation.user_id}"
        )

    def cancellation_job(self, contest):
        return Job.objects.get(
            contest=contest, job_type=JobType.CANCELLATION,
        )

    def complete_job(self, contest):
        job = self.cancellation_job(contest)
        tasks.process_contest_notification_job(job_id=job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.COMPLETED)
        return job

    def test_missing_cancellation_job_is_recreated_before_end(self):
        contest = self.make_canceled_contest()
        self.assertGreater(contest.ends_at, timezone.now())
        self.cancellation_job(contest).delete()
        tasks.reconcile_collective_jobs()
        tasks.reconcile_collective_jobs()
        self.assertEqual(Job.objects.filter(contest=contest).count(), 1)
        self.assertEqual(self.cancellation_job(contest).status, JobStatus.PENDING)

    def test_dispatcher_recovers_and_enqueues_cancellation_job(self):
        contest = self.make_canceled_contest()
        self.cancellation_job(contest).delete()
        with patch(f"{TASK_PATH}.enqueue_contest_notification_job") as enqueue:
            self.run_dispatcher()
        self.assertEqual(enqueue.call_count, 1)
        self.assertEqual(self.cancellation_job(contest).status, JobStatus.PENDING)

    def test_real_worker_processes_cancellation_before_end(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        job = self.complete_job(contest)
        self.assertEqual(job.processed_count, 1)
        self.assertEqual(job.created_count, 1)
        self.assert_notification_exists(self.cancellation_key(participation))

    def test_completed_job_recovers_deleted_notification(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        job = self.complete_job(contest)
        key = self.cancellation_key(participation)
        Notification.objects.filter(deduplication_key=key).delete()
        before = Job.objects.filter(pk=job.pk).values().get()
        self.run_reconciliation()
        self.run_reconciliation()
        self.assert_notification_exists(key)
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), before)

    def test_failed_job_recovers_notification_without_reset(self):
        contest = create_open_contest()
        participation = create_ineligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        job = self.cancellation_job(contest)
        Job.objects.filter(pk=job.pk).update(
            status=JobStatus.FAILED, attempts=1, consecutive_failures=1,
            started_at=timezone.now(), last_error="RuntimeError",
            next_attempt_at=timezone.now() + timedelta(minutes=10),
        )
        before = Job.objects.filter(pk=job.pk).values().get()
        tasks.reconcile_collective_notifications()
        self.assert_notification_exists(self.cancellation_key(participation))
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), before)

    def test_pending_job_prevents_repair(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        self.make_canceled_contest(contest)
        tasks.reconcile_collective_notifications()
        tasks.send_missing_collective_notification(
            participation_id=participation.pk, job_type=JobType.CANCELLATION,
        )
        self.assert_notification_missing(self.cancellation_key(participation))

    def test_reactivated_user_recovers_cancellation_notification(self):
        contest = create_open_contest()
        user = create_user(is_active=False)
        participation = create_eligible_participation(contest=contest, user=user)
        contest = self.make_canceled_contest(contest)
        self.complete_job(contest)
        tasks.reconcile_collective_notifications()
        self.assert_notification_missing(self.cancellation_key(participation))
        user.is_active = True
        user.save(update_fields=["is_active"])
        tasks.reconcile_collective_notifications()
        self.assert_notification_exists(self.cancellation_key(participation))

    def test_unaccepted_rules_prevent_cancellation_repair(self):
        contest = create_open_contest()
        participation = create_participation(
            contest=contest, accepted_rules=False, is_eligible=False,
        )
        contest = self.make_canceled_contest(contest)
        self.complete_job(contest)
        tasks.reconcile_collective_notifications()
        self.assert_notification_missing(self.cancellation_key(participation))

    def test_cancellation_repair_respects_batch_limit(self):
        contest = create_open_contest()
        participants = [create_eligible_participation(contest=contest) for _ in range(3)]
        contest = self.make_canceled_contest(contest)
        self.complete_job(contest)
        Notification.objects.filter(notification_type="contest_canceled").delete()
        with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 2):
            tasks.reconcile_collective_notifications()
            self.assertEqual(Notification.objects.filter(notification_type="contest_canceled").count(), 2)
            tasks.reconcile_collective_notifications()
        for participant in participants:
            self.assert_notification_exists(self.cancellation_key(participant))

    def test_obsolete_job_is_not_enqueued_or_processed_again(self):
        contest = create_closed_contest()
        job = create_notification_job(contest=contest)
        self.make_canceled_contest(contest)
        with patch.object(tasks.process_contest_notification_job, "configure") as configure:
            self.assertIsNone(tasks.enqueue_contest_notification_job(job_id=job.pk))
        configure.assert_not_called()
        with patch(f"{TASK_PATH}.enqueue_contest_notification_job") as enqueue:
            tasks.process_contest_notification_job(job_id=job.pk)
        enqueue.assert_not_called()
        job.refresh_from_db()
        self.assertEqual(job.status, JobStatus.CANCELED)
        self.assertEqual(job.attempts, 0)

    def test_canceled_contest_does_not_recover_closure_notification(self):
        contest = create_closed_contest()
        create_completed_notification_job(contest=contest)
        participation = create_eligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        self.complete_job(contest)
        tasks.reconcile_collective_jobs()
        tasks.reconcile_collective_notifications()
        tasks.send_missing_collective_notification(
            participation_id=participation.pk, job_type=JobType.CLOSURE,
        )
        self.assert_notification_missing(self.closure_key(participation))
        self.assert_notification_missing(self.results_key(participation))
        self.assert_notification_exists(self.cancellation_key(participation))

    @override_settings(CONTESTS_AUTOMATION_ENABLED=False)
    def test_disabled_automation_does_not_process_cancellation(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        job = self.cancellation_job(contest)
        tasks.process_contest_notification_job(job_id=job.pk)
        self.run_reconciliation()
        job.refresh_from_db()
        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.status, JobStatus.PENDING)
        self.assert_notification_missing(self.cancellation_key(participation))

    def test_repair_failure_rolls_back_notification(self):
        contest = create_open_contest()
        participation = create_eligible_participation(contest=contest)
        contest = self.make_canceled_contest(contest)
        self.complete_job(contest)
        key = self.cancellation_key(participation)
        Notification.objects.filter(deduplication_key=key).delete()

        def failing_notification(**kwargs):
            notify_contest_canceled(**kwargs)
            raise RuntimeError("Simulated cancellation repair failure")

        with patch(f"{TASK_PATH}.notify_contest_canceled", side_effect=failing_notification):
            with self.assertLogs(TASK_PATH, level="ERROR"):
                tasks.send_missing_collective_notification(
                    participation_id=participation.pk, job_type=JobType.CANCELLATION,
                )
        self.assert_notification_missing(key)
        tasks.reconcile_collective_notifications()
        self.assert_notification_exists(key)
