from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import (
    TestCase,
    TransactionTestCase,
    SimpleTestCase,
    override_settings,
)
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
)

from contests.services.notification_jobs import (
    NOTIFICATION_BATCH_SIZE,
    MAX_BATCH_SIZE,
    MAX_RETRY_DELAY_SECONDS,
    validate_job_contest,
    create_notification_job,
    get_dispatchable_notification_jobs,
    get_retry_delay,
    validate_batch_result,
    lock_notification_job,
    process_notification_job,
)

from contests.services.notifications import (
    notify_contest_closed,
    notify_contest_results,
    notify_contest_canceled,
)

from notifications.models import Notification

from contests.services.cancellation import cancel_contest

from .factories import (
    create_admin,
    create_user,
    create_open_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_finalized_contest,
    create_participation,
    create_eligible_participation,
    create_ineligible_participation,
    create_notification_job as make_job,
    create_completed_notification_job,
)


Job = ContestNotificationJob
JobType = Job.JobType
Status = Job.Status

SERVICE_PATH = "contests.services.notification_jobs"


# =========================================================
# SHARED TEST CASE
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class NotificationJobTestCase(TestCase):

    def assert_error(
        self,
        expected_code,
        operation,
        **kwargs,
    ):

        with self.assertRaises(ValidationError) as context:
            operation(**kwargs)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def create_participants(
        self,
        contest,
        count,
    ):

        return [
            create_eligible_participation(
                contest=contest,
            )
            for _ in range(count)
        ]

    def make_due(self, job):

        Job.objects.filter(pk=job.pk).update(
            next_attempt_at=(
                timezone.now()
                - timedelta(seconds=1)
            ),
        )

        job.refresh_from_db()

    def process(
        self,
        job,
        batch_size=500,
    ):

        result = process_notification_job(
            job_id=job.pk,
            batch_size=batch_size,
        )

        result.refresh_from_db()

        return result

    def assert_progress(
        self,
        job,
        *,
        processed,
        created,
        existing=0,
        skipped=0,
        cursor=None,
    ):

        job.refresh_from_db()

        self.assertEqual(
            job.processed_count,
            processed,
        )

        self.assertEqual(
            job.created_count,
            created,
        )

        self.assertEqual(
            job.existing_count,
            existing,
        )

        self.assertEqual(
            job.skipped_count,
            skipped,
        )

        self.assertEqual(
            job.processed_count,
            (
                job.created_count
                + job.existing_count
                + job.skipped_count
            ),
        )

        if cursor is not None:

            self.assertEqual(
                job.last_participation_id,
                cursor,
            )


# =========================================================
# CONFIGURATION AND RETRY STRATEGY
# =========================================================

class NotificationJobConfigurationTests(SimpleTestCase):

    def test_default_batch_size(self):

        self.assertEqual(
            NOTIFICATION_BATCH_SIZE,
            500,
        )

    def test_maximum_batch_size(self):

        self.assertEqual(
            MAX_BATCH_SIZE,
            2000,
        )

    def test_maximum_retry_delay(self):

        self.assertEqual(
            MAX_RETRY_DELAY_SECONDS,
            3600,
        )

    def test_exponential_retry_delays(self):

        expected = {
            1: 60,
            2: 120,
            3: 240,
            4: 480,
            5: 960,
            6: 1920,
            7: 3600,
            8: 3600,
            100: 3600,
        }

        for failures, seconds in expected.items():

            with self.subTest(failures=failures):

                self.assertEqual(
                    get_retry_delay(failures),
                    timedelta(seconds=seconds),
                )

    def test_zero_failures_returns_minimum_delay(self):

        self.assertEqual(
            get_retry_delay(0),
            timedelta(seconds=60),
        )

    def test_negative_failures_returns_minimum_delay(self):

        self.assertEqual(
            get_retry_delay(-1),
            timedelta(seconds=60),
        )


# =========================================================
# JOB CONTEST VALIDATION
# =========================================================

class JobContestValidationTests(
    NotificationJobTestCase,
):

    def test_closed_contest_accepts_closure_job(self):

        self.assertIsNone(
            validate_job_contest(
                contest=create_closed_contest(),
                job_type=JobType.CLOSURE,
            ),
        )

    def test_completed_contest_accepts_closure_job(self):

        self.assertIsNone(
            validate_job_contest(
                contest=create_completed_contest(),
                job_type=JobType.CLOSURE,
            ),
        )

    def test_finalized_contest_accepts_results_job(self):

        self.assertIsNone(
            validate_job_contest(
                contest=create_finalized_contest(),
                job_type=JobType.RESULTS,
            ),
        )

    def test_invalid_job_type_is_rejected(self):

        self.assert_error(
            "invalid_job_type",
            validate_job_contest,
            contest=create_closed_contest(),
            job_type="invalid",
        )

    def test_open_contest_is_rejected(self):

        self.assert_error(
            "contest_not_ended",
            validate_job_contest,
            contest=create_open_contest(),
            job_type=JobType.CLOSURE,
        )

    def test_expired_published_contest_is_rejected(self):

        self.assert_error(
            "contest_not_closed",
            validate_job_contest,
            contest=create_expired_contest(),
            job_type=JobType.CLOSURE,
        )

    def test_draft_contest_is_rejected(self):

        contest = create_expired_contest()

        contest.status = Contest.Status.DRAFT

        contest.save(update_fields=["status"])

        self.assert_error(
            "contest_not_closed",
            validate_job_contest,
            contest=contest,
            job_type=JobType.CLOSURE,
        )

    def test_canceled_contest_is_rejected(self):

        contest = create_expired_contest()

        contest.status = Contest.Status.CANCELED

        contest.save(update_fields=["status"])

        self.assert_error(
            "contest_not_closed",
            validate_job_contest,
            contest=contest,
            job_type=JobType.CLOSURE,
        )

    def test_unfinalized_results_are_rejected(self):

        self.assert_error(
            "results_not_finalized",
            validate_job_contest,
            contest=create_completed_contest(),
            job_type=JobType.RESULTS,
        )

    def test_closed_contest_cannot_create_results_job(self):

        self.assert_error(
            "results_not_finalized",
            validate_job_contest,
            contest=create_closed_contest(),
            job_type=JobType.RESULTS,
        )

    def test_future_finalization_is_rejected(self):

        contest = create_finalized_contest()

        contest.results_finalized_at = (
            timezone.now()
            + timedelta(days=1)
        )

        contest.save(
            update_fields=["results_finalized_at"],
        )

        self.assert_error(
            "results_not_finalized",
            validate_job_contest,
            contest=contest,
            job_type=JobType.RESULTS,
        )


# =========================================================
# JOB CREATION
# =========================================================

class NotificationJobCreationTests(
    NotificationJobTestCase,
):

    def test_create_closure_job(self):

        contest = create_closed_contest()

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertEqual(
            job.contest_id,
            contest.pk,
        )

        self.assertEqual(
            job.job_type,
            JobType.CLOSURE,
        )

        self.assertEqual(
            job.status,
            Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)

        self.assertEqual(
            job.consecutive_failures,
            0,
        )

        self.assertIsNone(job.started_at)

        self.assertIsNone(job.completed_at)

        self.assert_progress(
            job,
            processed=0,
            created=0,
            cursor=0,
        )

    def test_create_results_job(self):

        contest = create_finalized_contest()

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.RESULTS,
        )

        self.assertEqual(
            job.job_type,
            JobType.RESULTS,
        )

        self.assertEqual(
            job.status,
            Status.PENDING,
        )

    def test_job_creation_is_idempotent(self):

        contest = create_closed_contest()

        first = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        second = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
            ).count(),
            1,
        )

    def test_same_contest_can_have_two_job_types(self):

        contest = create_finalized_contest()

        closure = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        results = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.RESULTS,
        )

        self.assertNotEqual(
            closure.pk,
            results.pk,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
            ).count(),
            2,
        )

    def test_missing_contest_is_rejected(self):

        self.assert_error(
            "contest_not_found",
            create_notification_job,
            contest_id=999999,
            job_type=JobType.CLOSURE,
        )

        self.assertFalse(
            Job.objects.exists(),
        )

    def test_invalid_job_type_creates_nothing(self):

        contest = create_closed_contest()

        self.assert_error(
            "invalid_job_type",
            create_notification_job,
            contest_id=contest.pk,
            job_type="invalid",
        )

        self.assertFalse(
            Job.objects.exists(),
        )

    def test_open_contest_creates_no_job(self):

        contest = create_open_contest()

        self.assert_error(
            "contest_not_ended",
            create_notification_job,
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertFalse(
            Job.objects.exists(),
        )

    def test_existing_job_progress_is_preserved(self):

        contest = create_closed_contest()

        job = make_job(
            contest=contest,
            processed_count=10,
            created_count=8,
            existing_count=1,
            skipped_count=1,
            last_participation_id=25,
            attempts=3,
        )

        repeated = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertEqual(
            repeated.pk,
            job.pk,
        )

        self.assertEqual(
            repeated.attempts,
            3,
        )

        self.assert_progress(
            repeated,
            processed=10,
            created=8,
            existing=1,
            skipped=1,
            cursor=25,
        )

    def test_failed_job_metadata_is_preserved(self):

        contest = create_closed_contest()

        next_attempt = (
            timezone.now()
            + timedelta(minutes=5)
        )

        job = make_job(
            contest=contest,
            status=Status.FAILED,
            attempts=2,
            consecutive_failures=2,
            last_error="RuntimeError",
            next_attempt_at=next_attempt,
            started_at=timezone.now(),
        )

        repeated = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertEqual(repeated.pk, job.pk)

        self.assertEqual(
            repeated.status,
            Status.FAILED,
        )

        self.assertEqual(
            repeated.consecutive_failures,
            2,
        )

        self.assertEqual(
            repeated.last_error,
            "RuntimeError",
        )

        self.assertEqual(
            repeated.next_attempt_at,
            next_attempt,
        )

    def test_completed_job_is_not_reset(self):

        contest = create_closed_contest()

        job = create_completed_notification_job(
            contest=contest,
        )

        completed_at = job.completed_at

        repeated = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.CLOSURE,
        )

        self.assertEqual(repeated.pk, job.pk)

        self.assertEqual(
            repeated.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            repeated.completed_at,
            completed_at,
        )


# =========================================================
# DISPATCHABLE JOBS
# =========================================================

class DispatchableNotificationJobTests(
    NotificationJobTestCase,
):

    def make_status_job(
        self,
        status,
        *,
        due=True,
    ):

        now = timezone.now()

        overrides = {
            "status": status,
            "next_attempt_at": (
                now - timedelta(minutes=1)
                if due
                else now + timedelta(minutes=10)
            ),
        }

        if status in (
            Status.PROCESSING,
            Status.FAILED,
            Status.COMPLETED,
        ):

            overrides.update({
                "started_at": now,
                "attempts": 1,
            })

        if status == Status.COMPLETED:

            overrides["completed_at"] = now

        if status == Status.FAILED:

            overrides.update({
                "consecutive_failures": 1,
                "last_error": "RuntimeError",
            })

        return make_job(
            contest=create_closed_contest(),
            **overrides,
        )

    def test_due_pending_job_is_dispatchable(self):

        job = self.make_status_job(
            Status.PENDING,
        )

        self.assertIn(
            job,
            get_dispatchable_notification_jobs(),
        )

    def test_due_failed_job_is_dispatchable(self):

        job = self.make_status_job(
            Status.FAILED,
        )

        self.assertIn(
            job,
            get_dispatchable_notification_jobs(),
        )

    def test_due_processing_job_is_recoverable(self):

        job = self.make_status_job(
            Status.PROCESSING,
        )

        self.assertIn(
            job,
            get_dispatchable_notification_jobs(),
        )

    def test_completed_job_is_not_dispatchable(self):

        job = self.make_status_job(
            Status.COMPLETED,
        )

        self.assertNotIn(
            job,
            get_dispatchable_notification_jobs(),
        )

    def test_future_jobs_are_not_dispatchable(self):

        for status in (
            Status.PENDING,
            Status.FAILED,
            Status.PROCESSING,
        ):

            with self.subTest(status=status):

                job = self.make_status_job(
                    status,
                    due=False,
                )

                self.assertNotIn(
                    job,
                    get_dispatchable_notification_jobs(),
                )

    def test_dispatch_order_uses_next_attempt_at(self):

        now = timezone.now()

        later = make_job(
            contest=create_closed_contest(),
            next_attempt_at=(
                now - timedelta(minutes=1)
            ),
        )

        earlier = make_job(
            contest=create_closed_contest(),
            next_attempt_at=(
                now - timedelta(minutes=5)
            ),
        )

        self.assertEqual(
            list(
                get_dispatchable_notification_jobs()
                .values_list("pk", flat=True)
            ),
            [earlier.pk, later.pk],
        )

    def test_equal_dates_are_ordered_by_pk(self):

        due_at = (
            timezone.now()
            - timedelta(minutes=1)
        )

        first = make_job(
            contest=create_closed_contest(),
            next_attempt_at=due_at,
        )

        second = make_job(
            contest=create_closed_contest(),
            next_attempt_at=due_at,
        )

        self.assertEqual(
            list(
                get_dispatchable_notification_jobs()
                .values_list("pk", flat=True)
            ),
            [first.pk, second.pk],
        )


# =========================================================
# BATCH RESULT VALIDATION
# =========================================================

class BatchResultValidationTests(SimpleTestCase):

    def setUp(self):

        self.job = Job(
            contest_id=1,
            last_participation_id=10,
        )

        self.result = {
            "contest_id": 1,
            "processed_count": 3,
            "created_count": 1,
            "existing_count": 1,
            "skipped_count": 1,
            "last_participation_id": 15,
            "has_more": False,
        }

    def validate(self, **overrides):

        result = dict(self.result)

        result.update(overrides)

        return validate_batch_result(
            result=result,
            job=self.job,
            batch_size=5,
        )

    def test_valid_batch_is_accepted(self):

        self.assertIsNone(
            self.validate(),
        )

    def test_valid_batch_with_more_records(self):

        self.assertIsNone(
            self.validate(
                processed_count=5,
                created_count=3,
                has_more=True,
            ),
        )

    def test_empty_final_batch_is_accepted(self):

        self.assertIsNone(
            self.validate(
                processed_count=0,
                created_count=0,
                existing_count=0,
                skipped_count=0,
                last_participation_id=10,
                has_more=False,
            ),
        )

    def test_missing_counter_is_rejected(self):

        result = dict(self.result)

        del result["created_count"]

        with self.assertRaises(ValueError):

            validate_batch_result(
                result=result,
                job=self.job,
                batch_size=5,
            )

    def test_invalid_counter_types_are_rejected(self):

        fields = (
            "processed_count",
            "created_count",
            "existing_count",
            "skipped_count",
            "last_participation_id",
        )

        for field in fields:

            for value in (
                True,
                False,
                None,
                "1",
                1.5,
            ):

                with self.subTest(
                    field=field,
                    value=value,
                ):

                    with self.assertRaises(ValueError):

                        self.validate(
                            **{field: value},
                        )

    def test_negative_counters_are_rejected(self):

        for field in (
            "processed_count",
            "created_count",
            "existing_count",
            "skipped_count",
            "last_participation_id",
        ):

            with self.subTest(field=field):

                with self.assertRaises(ValueError):

                    self.validate(
                        **{field: -1},
                    )

    def test_processed_count_cannot_exceed_batch_size(self):

        with self.assertRaises(ValueError):

            self.validate(
                processed_count=6,
                created_count=4,
            )

    def test_inconsistent_counter_sum_is_rejected(self):

        with self.assertRaises(ValueError):

            self.validate(
                processed_count=4,
            )

    def test_cursor_cannot_move_backwards(self):

        with self.assertRaises(ValueError):

            self.validate(
                last_participation_id=9,
            )

    def test_nonempty_batch_must_advance_cursor(self):

        with self.assertRaises(ValueError):

            self.validate(
                last_participation_id=10,
            )

    def test_empty_batch_cannot_advance_cursor(self):

        with self.assertRaises(ValueError):

            self.validate(
                processed_count=0,
                created_count=0,
                existing_count=0,
                skipped_count=0,
                last_participation_id=11,
            )

    def test_empty_batch_cannot_have_more_records(self):

        with self.assertRaises(ValueError):

            self.validate(
                processed_count=0,
                created_count=0,
                existing_count=0,
                skipped_count=0,
                last_participation_id=10,
                has_more=True,
            )

    def test_has_more_must_be_boolean(self):

        for value in (
            0,
            1,
            "true",
            None,
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.validate(
                        has_more=value,
                    )

    def test_missing_has_more_is_rejected(self):

        result = dict(self.result)

        del result["has_more"]

        with self.assertRaises(ValueError):

            validate_batch_result(
                result=result,
                job=self.job,
                batch_size=5,
            )


    def test_non_dictionary_result_is_rejected(self):
        for result in (None, [], (), True, 1, "invalid"):
            with self.subTest(result=result):
                with self.assertRaisesMessage(
                    ValueError, "Invalid notification batch result."
                ):
                    validate_batch_result(
                        result=result, job=self.job, batch_size=5,
                    )

    def test_missing_contest_id_is_rejected(self):
        result = dict(self.result)
        del result["contest_id"]
        with self.assertRaisesMessage(
            ValueError, "Invalid notification batch contest."
        ):
            validate_batch_result(
                result=result, job=self.job, batch_size=5,
            )

    def test_invalid_contest_id_types_are_rejected(self):
        for value in (True, False, 1.0, "1", None, [], {}):
            with self.subTest(value=value):
                with self.assertRaisesMessage(
                    ValueError, "Invalid notification batch contest."
                ):
                    self.validate(contest_id=value)

    def test_foreign_contest_id_is_rejected(self):
        with self.assertRaisesMessage(
            ValueError, "Invalid notification batch contest."
        ):
            self.validate(contest_id=2)

    def test_partial_batch_with_more_records_is_rejected(self):
        with self.assertRaisesMessage(
            ValueError, "Inconsistent notification batch result."
        ):
            self.validate(has_more=True)


# =========================================================
# TRANSACTIONAL LOCKING
# =========================================================

class NotificationJobLockingTests(
    NotificationJobTestCase,
):

    def test_lock_returns_contest_and_job(self):

        contest = create_closed_contest()

        job = make_job(contest=contest)

        with transaction.atomic():

            locked_contest, locked_job = (
                lock_notification_job(
                    job_id=job.pk,
                )
            )

            self.assertEqual(
                locked_contest.pk,
                contest.pk,
            )

            self.assertEqual(
                locked_job.pk,
                job.pk,
            )

    def test_missing_job_is_rejected(self):

        with transaction.atomic():

            self.assert_error(
                "job_not_found",
                lock_notification_job,
                job_id=999999,
            )


@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
)
class NotificationJobTransactionGuardTests(
    TransactionTestCase,
):

    def test_lock_requires_active_transaction(self):

        self.assertFalse(
            transaction.get_connection().in_atomic_block,
        )

        with self.assertRaises(RuntimeError):

            lock_notification_job(
                job_id=999999,
            )


# =========================================================
# SUCCESSFUL JOB PROCESSING
# =========================================================

class NotificationJobProcessingTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

    def test_missing_job_is_rejected(self):

        self.assert_error(
            "job_not_found",
            process_notification_job,
            job_id=999999,
        )

    def test_invalid_batch_sizes_are_rejected(self):

        for batch_size in (
            0,
            -1,
            2001,
            True,
            False,
            None,
            "500",
            1.5,
        ):

            with self.subTest(
                batch_size=batch_size,
            ):

                self.assert_error(
                    "invalid_batch_size",
                    process_notification_job,
                    job_id=self.job.pk,
                    batch_size=batch_size,
                )

        self.job.refresh_from_db()

        self.assertEqual(
            self.job.attempts,
            0,
        )

    def test_empty_job_completes_successfully(self):

        job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )

        self.assertEqual(job.attempts, 1)

        self.assertIsNotNone(job.started_at)

        self.assertIsNotNone(job.completed_at)

        self.assertGreaterEqual(
            job.completed_at,
            job.started_at,
        )

        self.assert_progress(
            job,
            processed=0,
            created=0,
            cursor=0,
        )

    def test_single_batch_creates_notifications(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            job,
            processed=3,
            created=3,
            cursor=participants[-1].pk,
        )

        self.assertEqual(
            Notification.objects.filter(
                notification_type="contest_closed",
            ).count(),
            3,
        )

    def test_multiple_batches_preserve_progress(self):

        participants = self.create_participants(
            self.contest,
            5,
        )

        first = self.process(
            self.job,
            batch_size=2,
        )

        self.assertEqual(
            first.status,
            Status.PENDING,
        )

        self.assertIsNone(first.completed_at)

        started_at = first.started_at

        self.assert_progress(
            first,
            processed=2,
            created=2,
            cursor=participants[1].pk,
        )

        second = self.process(
            first,
            batch_size=2,
        )

        self.assertEqual(
            second.status,
            Status.PENDING,
        )

        self.assert_progress(
            second,
            processed=4,
            created=4,
            cursor=participants[3].pk,
        )

        third = self.process(
            second,
            batch_size=2,
        )

        self.assertEqual(
            third.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            third.attempts,
            3,
        )

        self.assertEqual(
            third.started_at,
            started_at,
        )

        self.assert_progress(
            third,
            processed=5,
            created=5,
            cursor=participants[4].pk,
        )

        self.assertEqual(
            Notification.objects.count(),
            5,
        )

    def test_exact_batch_size_completes_job(self):

        self.create_participants(
            self.contest,
            2,
        )

        job = self.process(
            self.job,
            batch_size=2,
        )

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            job,
            processed=2,
            created=2,
        )

    def test_existing_notifications_are_counted(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        original, _ = notify_contest_closed(
            participation=participants[0],
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=3,
            created=2,
            existing=1,
            cursor=participants[-1].pk,
        )

        self.assertEqual(
            Notification.objects.count(),
            3,
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=original.pk,
            ).exists(),
        )

    def test_existing_read_status_is_preserved(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        notification, _ = notify_contest_closed(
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

        original_read_at = notification.read_at

        job = self.process(self.job)

        notification.refresh_from_db()

        self.assertTrue(notification.is_read)

        self.assertEqual(
            notification.read_at,
            original_read_at,
        )

        self.assert_progress(
            job,
            processed=1,
            created=0,
            existing=1,
        )

    def test_ineligible_participants_are_included(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=1,
            created=1,
        )

        self.assertTrue(
            Notification.objects.filter(
                user_id=participation.user_id,
                notification_type="contest_closed",
            ).exists(),
        )

    def test_inactive_participants_are_excluded(self):

        create_eligible_participation(
            contest=self.contest,
            user=create_user(is_active=False),
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=0,
            created=0,
            skipped=0,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

    def test_unaccepted_rules_are_excluded(self):

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=0,
            created=0,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

    def test_other_contest_participants_are_excluded(self):

        own = create_eligible_participation(
            contest=self.contest,
        )

        foreign = create_eligible_participation(
            contest=create_closed_contest(),
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=1,
            created=1,
            cursor=own.pk,
        )

        self.assertFalse(
            Notification.objects.filter(
                user_id=foreign.user_id,
            ).exists(),
        )

    def test_skipped_notification_is_counted(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        with patch(
            "contests.services.closure.notify_contest_closed",
            return_value=(None, False),
        ):

            job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            job,
            processed=1,
            created=0,
            skipped=1,
            cursor=participation.pk,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

    def test_maximum_batch_size_is_accepted(self):

        job = self.process(
            self.job,
            batch_size=2000,
        )

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )


# =========================================================
# RESULTS JOB PROCESSING
# =========================================================

class ResultsJobProcessingTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_finalized_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.RESULTS,
        )

    def test_results_job_creates_results_notifications(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            job,
            processed=3,
            created=3,
            cursor=participants[-1].pk,
        )

        self.assertEqual(
            Notification.objects.filter(
                notification_type="contest_results",
            ).count(),
            3,
        )

        self.assertFalse(
            Notification.objects.filter(
                notification_type="contest_closed",
            ).exists(),
        )

    def test_results_job_processes_multiple_batches(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        first = self.process(
            self.job,
            batch_size=2,
        )

        self.assertEqual(
            first.status,
            Status.PENDING,
        )

        self.assert_progress(
            first,
            processed=2,
            created=2,
            cursor=participants[1].pk,
        )

        second = self.process(
            first,
            batch_size=2,
        )

        self.assertEqual(
            second.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            second,
            processed=3,
            created=3,
            cursor=participants[2].pk,
        )

    def test_existing_results_notifications_are_counted(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        notify_contest_results(
            participation=participation,
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=1,
            created=0,
            existing=1,
        )

    def test_ineligible_participant_receives_results(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        job = self.process(self.job)

        self.assert_progress(
            job,
            processed=1,
            created=1,
        )

        self.assertTrue(
            Notification.objects.filter(
                user_id=participation.user_id,
                notification_type="contest_results",
            ).exists(),
        )

    def test_closure_and_results_jobs_are_independent(self):

        self.create_participants(
            self.contest,
            3,
        )

        closure_job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

        closure_job = self.process(closure_job)

        results_job = self.process(self.job)

        self.assertEqual(
            closure_job.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            results_job.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            Notification.objects.filter(
                notification_type="contest_closed",
            ).count(),
            3,
        )

        self.assertEqual(
            Notification.objects.filter(
                notification_type="contest_results",
            ).count(),
            3,
        )

        self.assertEqual(
            Notification.objects.count(),
            6,
        )


# =========================================================
# PROCESSING IDEMPOTENCY AND RECOVERY
# =========================================================

class NotificationJobIdempotencyTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

    def test_completed_job_is_not_processed_again(self):

        self.create_participants(
            self.contest,
            2,
        )

        first = self.process(self.job)

        completed_at = first.completed_at

        attempts = first.attempts

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
        ) as processor:

            second = self.process(first)

        processor.assert_not_called()

        self.assertEqual(
            second.attempts,
            attempts,
        )

        self.assertEqual(
            second.completed_at,
            completed_at,
        )

        self.assert_progress(
            second,
            processed=2,
            created=2,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )

    def test_future_pending_job_is_not_processed(self):

        Job.objects.filter(
            pk=self.job.pk,
        ).update(
            next_attempt_at=(
                timezone.now()
                + timedelta(minutes=5)
            ),
        )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
        ) as processor:

            job = self.process(self.job)

        processor.assert_not_called()

        self.assertEqual(
            job.status,
            Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)

        self.assertIsNone(job.started_at)

    def test_future_failed_job_is_not_retried(self):

        Job.objects.filter(
            pk=self.job.pk,
        ).update(
            status=Status.FAILED,
            attempts=1,
            consecutive_failures=1,
            last_error="RuntimeError",
            started_at=timezone.now(),
            next_attempt_at=(
                timezone.now()
                + timedelta(minutes=5)
            ),
        )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
        ) as processor:

            job = self.process(self.job)

        processor.assert_not_called()

        self.assertEqual(
            job.status,
            Status.FAILED,
        )

        self.assertEqual(job.attempts, 1)

        self.assertEqual(
            job.consecutive_failures,
            1,
        )

    def test_interrupted_processing_job_can_resume(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        first = self.process(
            self.job,
            batch_size=1,
        )

        started_at = first.started_at

        Job.objects.filter(
            pk=first.pk,
        ).update(
            status=Status.PROCESSING,
        )

        self.make_due(first)

        resumed = self.process(
            first,
            batch_size=2,
        )

        self.assertEqual(
            resumed.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            resumed.started_at,
            started_at,
        )

        self.assert_progress(
            resumed,
            processed=3,
            created=3,
            cursor=participants[-1].pk,
        )

        self.assertEqual(
            Notification.objects.count(),
            3,
        )


# =========================================================
# FAILURE HANDLING AND RETRY
# =========================================================

class NotificationJobFailureTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

    def fail_job(self):

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=RuntimeError(
                "Sensitive internal exception details",
            ),
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                return self.process(self.job)

    def test_failure_records_retry_metadata(self):

        before = timezone.now()

        job = self.fail_job()

        after = timezone.now()

        self.assertEqual(
            job.status,
            Status.FAILED,
        )

        self.assertEqual(job.attempts, 1)

        self.assertEqual(
            job.consecutive_failures,
            1,
        )

        self.assertEqual(
            job.last_error,
            "RuntimeError",
        )

        self.assertIsNotNone(job.started_at)

        self.assertIsNone(job.completed_at)

        self.assertGreaterEqual(
            job.next_attempt_at,
            before + timedelta(seconds=60),
        )

        self.assertLessEqual(
            job.next_attempt_at,
            after + timedelta(seconds=60),
        )

        self.assert_progress(
            job,
            processed=0,
            created=0,
            cursor=0,
        )

    def test_sensitive_exception_details_are_not_persisted(self):

        job = self.fail_job()

        self.assertEqual(
            job.last_error,
            "RuntimeError",
        )

        self.assertNotIn(
            "Sensitive",
            job.last_error,
        )

    def test_second_failure_increases_retry_delay(self):

        first = self.fail_job()

        self.make_due(first)

        before = timezone.now()

        second = self.fail_job()

        after = timezone.now()

        self.assertEqual(
            second.attempts,
            2,
        )

        self.assertEqual(
            second.consecutive_failures,
            2,
        )

        self.assertGreaterEqual(
            second.next_attempt_at,
            before + timedelta(seconds=120),
        )

        self.assertLessEqual(
            second.next_attempt_at,
            after + timedelta(seconds=120),
        )

    def test_successful_retry_resets_failure_metadata(self):

        self.create_participants(
            self.contest,
            2,
        )

        failed = self.fail_job()

        started_at = failed.started_at

        self.make_due(failed)

        recovered = self.process(failed)

        self.assertEqual(
            recovered.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            recovered.attempts,
            2,
        )

        self.assertEqual(
            recovered.consecutive_failures,
            0,
        )

        self.assertEqual(
            recovered.last_error,
            "",
        )

        self.assertEqual(
            recovered.started_at,
            started_at,
        )

        self.assert_progress(
            recovered,
            processed=2,
            created=2,
        )

    def test_failed_job_is_not_retried_before_due_date(self):

        failed = self.fail_job()

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
        ) as processor:

            repeated = self.process(failed)

        processor.assert_not_called()

        self.assertEqual(
            repeated.attempts,
            1,
        )

        self.assertEqual(
            repeated.consecutive_failures,
            1,
        )

    def test_canceled_contest_stops_obsolete_closure_job(self):
        # Simulate a legacy contest with an obsolete job still pending.
        self.contest.status = Contest.Status.CANCELED
        self.contest.save(update_fields=["status"])
        job = self.process(self.job)
        self.assertEqual(job.status, Status.CANCELED)
        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.consecutive_failures, 0)
        self.assertIsNone(job.completed_at)
        self.assertFalse(Notification.objects.exists())

    def test_removed_finalization_marks_results_job_failed(self):

        contest = create_finalized_contest()

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.RESULTS,
        )

        contest.results_finalized_at = None

        contest.results_finalized_by = None

        contest.save(
            update_fields=[
                "results_finalized_at",
                "results_finalized_by",
            ],
        )

        with self.assertLogs(
            SERVICE_PATH,
            level="ERROR",
        ):

            failed = self.process(job)

        self.assertEqual(
            failed.status,
            Status.FAILED,
        )

        self.assertEqual(
            failed.last_error,
            "ValidationError",
        )

        self.assertFalse(
            Notification.objects.exists(),
        )


# =========================================================
# ATOMIC BATCH ROLLBACK
# =========================================================

class NotificationJobRollbackTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

    def test_partial_batch_failure_rolls_back_notifications(self):

        participants = self.create_participants(
            self.contest,
            3,
        )

        def failing_processor(**kwargs):

            notify_contest_closed(
                participation=participants[0],
            )

            notify_contest_closed(
                participation=participants[1],
            )

            raise RuntimeError(
                "Simulated batch failure",
            )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=failing_processor,
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.FAILED,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

        self.assert_progress(
            job,
            processed=0,
            created=0,
            cursor=0,
        )

        self.assertEqual(
            job.attempts,
            1,
        )

        self.assertEqual(
            job.consecutive_failures,
            1,
        )

    def test_invalid_batch_result_rolls_back_notifications(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        def invalid_processor(**kwargs):

            notify_contest_closed(
                participation=participation,
            )

            return {
                "contest_id": self.contest.pk,
                "processed_count": 1,
                "created_count": 2,
                "existing_count": 0,
                "skipped_count": 0,
                "last_participation_id": (
                    participation.pk
                ),
                "has_more": False,
            }

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=invalid_processor,
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                job = self.process(self.job)

        self.assertEqual(
            job.status,
            Status.FAILED,
        )

        self.assertEqual(
            job.last_error,
            "ValueError",
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

        self.assert_progress(
            job,
            processed=0,
            created=0,
            cursor=0,
        )

    def test_failed_second_batch_preserves_first_batch(self):

        participants = self.create_participants(
            self.contest,
            4,
        )

        first = self.process(
            self.job,
            batch_size=2,
        )

        self.assert_progress(
            first,
            processed=2,
            created=2,
            cursor=participants[1].pk,
        )

        original_notification_ids = set(
            Notification.objects.values_list(
                "pk",
                flat=True,
            )
        )

        def failing_processor(**kwargs):

            self.assertEqual(
                kwargs["after_participation_id"],
                participants[1].pk,
            )

            notify_contest_closed(
                participation=participants[2],
            )

            raise RuntimeError(
                "Second batch failure",
            )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=failing_processor,
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                failed = self.process(
                    first,
                    batch_size=2,
                )

        self.assertEqual(
            failed.status,
            Status.FAILED,
        )

        self.assert_progress(
            failed,
            processed=2,
            created=2,
            cursor=participants[1].pk,
        )

        self.assertEqual(
            set(
                Notification.objects.values_list(
                    "pk",
                    flat=True,
                )
            ),
            original_notification_ids,
        )

        self.make_due(failed)

        recovered = self.process(
            failed,
            batch_size=2,
        )

        self.assertEqual(
            recovered.status,
            Status.COMPLETED,
        )

        self.assertEqual(
            recovered.attempts,
            3,
        )

        self.assertEqual(
            recovered.consecutive_failures,
            0,
        )

        self.assert_progress(
            recovered,
            processed=4,
            created=4,
            cursor=participants[-1].pk,
        )

        self.assertEqual(
            Notification.objects.count(),
            4,
        )

    def test_existing_notification_survives_failed_batch(self):

        participants = self.create_participants(
            self.contest,
            2,
        )

        original, _ = notify_contest_closed(
            participation=participants[0],
        )

        def failing_processor(**kwargs):

            notify_contest_closed(
                participation=participants[0],
            )

            notify_contest_closed(
                participation=participants[1],
            )

            raise RuntimeError(
                "Batch failure",
            )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=failing_processor,
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                failed = self.process(self.job)

        self.assertEqual(
            failed.status,
            Status.FAILED,
        )

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=original.pk,
            ).exists(),
        )

        self.make_due(failed)

        recovered = self.process(failed)

        self.assert_progress(
            recovered,
            processed=2,
            created=1,
            existing=1,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )

    def test_results_batch_failure_rolls_back_notifications(self):

        contest = create_finalized_contest()

        participation = create_eligible_participation(
            contest=contest,
        )

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=JobType.RESULTS,
        )

        def failing_processor(**kwargs):

            notify_contest_results(
                participation=participation,
            )

            raise RuntimeError(
                "Results batch failure",
            )

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_results_notifications",
            side_effect=failing_processor,
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                failed = self.process(job)

        self.assertEqual(
            failed.status,
            Status.FAILED,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )

        self.assert_progress(
            failed,
            processed=0,
            created=0,
            cursor=0,
        )

        self.make_due(failed)

        recovered = self.process(failed)

        self.assertEqual(
            recovered.status,
            Status.COMPLETED,
        )

        self.assert_progress(
            recovered,
            processed=1,
            created=1,
            cursor=participation.pk,
        )

    def test_outer_transaction_rollback_removes_progress(self):

        self.create_participants(
            self.contest,
            2,
        )

        with self.assertRaises(RuntimeError):

            with transaction.atomic():

                job = self.process(self.job)

                self.assertEqual(
                    job.status,
                    Status.COMPLETED,
                )

                self.assertEqual(
                    Notification.objects.count(),
                    2,
                )

                raise RuntimeError(
                    "Outer transaction rollback",
                )

        self.job.refresh_from_db()

        self.assertEqual(
            self.job.status,
            Status.PENDING,
        )

        self.assertEqual(
            self.job.attempts,
            0,
        )

        self.assertIsNone(
            self.job.started_at,
        )

        self.assertIsNone(
            self.job.completed_at,
        )

        self.assert_progress(
            self.job,
            processed=0,
            created=0,
            cursor=0,
        )

        self.assertFalse(
            Notification.objects.exists(),
        )


    def assert_invalid_result_rolls_back(self, overrides, message):
        participants = self.create_participants(self.contest, 3)
        first = self.process(self.job, batch_size=1)
        original_ids = set(Notification.objects.values_list("pk", flat=True))
        self.make_due(first)

        def invalid_processor(**kwargs):
            notify_contest_closed(participation=participants[1])
            result = {
                "contest_id": self.contest.pk,
                "processed_count": 1,
                "created_count": 1,
                "existing_count": 0,
                "skipped_count": 0,
                "last_participation_id": participants[1].pk,
                "has_more": False,
            }
            result.update(overrides)
            return result

        with patch(
            f"{SERVICE_PATH}.process_contest_closure_notifications",
            side_effect=invalid_processor,
        ):
            with self.assertLogs(SERVICE_PATH, level="ERROR") as logs:
                failed = self.process(first, batch_size=2)

        self.assertTrue(any(message in entry for entry in logs.output))
        self.assertEqual(failed.status, Status.FAILED)
        self.assertEqual(failed.last_error, "ValueError")
        self.assertEqual(failed.attempts, 2)
        self.assertEqual(failed.consecutive_failures, 1)
        self.assertIsNone(failed.completed_at)
        self.assert_progress(
            failed, processed=1, created=1, cursor=participants[0].pk,
        )
        self.assertEqual(
            set(Notification.objects.values_list("pk", flat=True)),
            original_ids,
        )
        self.make_due(failed)
        recovered = self.process(failed, batch_size=2)
        self.assertEqual(recovered.status, Status.COMPLETED)
        self.assertEqual(recovered.consecutive_failures, 0)
        self.assert_progress(
            recovered, processed=3, created=3, cursor=participants[-1].pk,
        )
        self.assertEqual(Notification.objects.count(), 3)

    def test_foreign_contest_result_rolls_back_notifications(self):
        foreign = create_closed_contest()
        self.assert_invalid_result_rolls_back(
            {"contest_id": foreign.pk},
            "Invalid notification batch contest.",
        )

    def test_partial_batch_with_more_records_rolls_back_notifications(self):
        self.assert_invalid_result_rolls_back(
            {"has_more": True},
            "Inconsistent notification batch result.",
        )


# =========================================================
# POST-COMMIT CALLBACKS
# =========================================================

class NotificationJobCommitCallbackTests(
    NotificationJobTestCase,
):

    def setUp(self):

        self.contest = create_closed_contest()

        self.job = create_notification_job(
            contest_id=self.contest.pk,
            job_type=JobType.CLOSURE,
        )

    def test_success_schedules_commit_callback(self):

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            self.process(self.job)

        self.assertEqual(
            len(callbacks),
            1,
        )

    def test_commit_callback_logs_success(self):

        with self.assertLogs(
            SERVICE_PATH,
            level="INFO",
        ) as logs:

            with self.captureOnCommitCallbacks(
                execute=True,
            ):

                self.process(self.job)

        self.assertTrue(
            any(
                "Contest notification batch committed"
                in message
                for message in logs.output
            ),
        )

    def test_failed_batch_has_no_success_callback(self):

        with patch(
            f"{SERVICE_PATH}."
            "process_contest_closure_notifications",
            side_effect=RuntimeError(
                "Simulated failure",
            ),
        ):

            with self.assertLogs(
                SERVICE_PATH,
                level="ERROR",
            ):

                with self.captureOnCommitCallbacks(
                    execute=False,
                ) as callbacks:

                    self.process(self.job)

        self.assertEqual(
            len(callbacks),
            0,
        )

    def test_completed_job_has_no_new_callback(self):

        completed = self.process(self.job)

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            self.process(completed)

        self.assertEqual(
            len(callbacks),
            0,
        )

    def test_rollback_discards_commit_callback(self):

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            with self.assertRaises(RuntimeError):

                with transaction.atomic():

                    self.process(self.job)

                    raise RuntimeError(
                        "Rollback",
                    )

        self.assertEqual(
            len(callbacks),
            0,
        )

# =========================================================
# CANCELLATION JOB PROCESSING
# =========================================================

class CancellationJobTests(NotificationJobTestCase):

    def setUp(self):
        self.contest = create_open_contest()
        self.operator = create_admin()

    def cancel(self):
        self.contest = cancel_contest(
            contest_id=self.contest.pk,
            operator=self.operator,
            reason="Internal test reason",
        )
        return Job.objects.get(
            contest=self.contest, job_type=JobType.CANCELLATION,
        )

    def test_cancellation_job_requires_canceled_contest(self):
        for contest in (self.contest, create_closed_contest(), create_completed_contest()):
            with self.subTest(status=contest.status):
                self.assert_error(
                    "contest_not_canceled", create_notification_job,
                    contest_id=contest.pk, job_type=JobType.CANCELLATION,
                )
        self.assertFalse(Job.objects.exists())

    def test_cancellation_job_creation_is_idempotent(self):
        job = self.cancel()
        repeated = create_notification_job(
            contest_id=self.contest.pk, job_type=JobType.CANCELLATION,
        )
        self.assertEqual(job.pk, repeated.pk)
        self.assertEqual(job.status, Status.PENDING)
        self.assertIn(job, get_dispatchable_notification_jobs())
        self.assertEqual(self.contest.notification_jobs.count(), 1)

    def test_process_before_end_date(self):
        participants = self.create_participants(self.contest, 2)
        job = self.cancel()
        self.assertGreater(self.contest.ends_at, timezone.now())
        job = self.process(job)
        self.assertEqual(job.status, Status.COMPLETED)
        self.assert_progress(job, processed=2, created=2, cursor=participants[-1].pk)
        self.assertEqual(Notification.objects.filter(notification_type="contest_canceled").count(), 2)
        self.assertFalse(Notification.objects.exclude(notification_type="contest_canceled").exists())

    def test_multiple_batches(self):
        participants = self.create_participants(self.contest, 5)
        job = self.cancel()
        for count in (2, 4, 5):
            job = self.process(job, batch_size=2)
            self.assert_progress(job, processed=count, created=count, cursor=participants[count-1].pk)
            self.assertEqual(job.status, Status.COMPLETED if count == 5 else Status.PENDING)
        self.assertEqual(job.attempts, 3)
        self.assertEqual(Notification.objects.count(), 5)

    def test_existing_notification_is_counted(self):
        participant = create_eligible_participation(contest=self.contest)
        job = self.cancel()
        participant.refresh_from_db()
        notify_contest_canceled(participation=participant)
        job = self.process(job)
        self.assert_progress(job, processed=1, created=0, existing=1)
        self.assertEqual(Notification.objects.count(), 1)

    def test_completed_cancellation_job_is_not_reprocessed(self):
        self.create_participants(self.contest, 1)
        job = self.process(self.cancel())
        snapshot = Job.objects.filter(pk=job.pk).values().get()
        with patch(f"{SERVICE_PATH}.process_contest_cancellation_notifications") as processor:
            self.process(job)
        processor.assert_not_called()
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), snapshot)
        self.assertEqual(Notification.objects.count(), 1)

    def test_canceled_job_is_terminal_and_not_dispatchable(self):
        job = make_job(contest=self.contest, status=Status.CANCELED)
        self.make_due(job)
        snapshot = Job.objects.filter(pk=job.pk).values().get()
        self.assertNotIn(job, get_dispatchable_notification_jobs())
        with patch(f"{SERVICE_PATH}.process_contest_closure_notifications") as processor:
            self.process(job)
        processor.assert_not_called()
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), snapshot)

    def test_obsolete_jobs_stop_even_before_retry_date(self):
        self.cancel()
        for job_type in (JobType.CLOSURE, JobType.RESULTS):
            for status in (Status.PENDING, Status.PROCESSING, Status.FAILED):
                with self.subTest(job_type=job_type, status=status):
                    # Deliberately simulate a stale job bypassing service validation.
                    job = make_job(
                        contest=self.contest, job_type=job_type, status=status,
                        started_at=timezone.now(), attempts=2,
                        processed_count=1, created_count=1, last_participation_id=10,
                        next_attempt_at=timezone.now()+timedelta(minutes=10),
                    )
                    job = self.process(job)
                    self.assertEqual(job.status, Status.CANCELED)
                    self.assertEqual(job.attempts, 2)
                    self.assertIsNone(job.completed_at)
                    self.assert_progress(job, processed=1, created=1, cursor=10)
                    self.assertNotIn(job, get_dispatchable_notification_jobs())
                    job.delete()
        self.assertFalse(Notification.objects.exists())

    def test_failed_second_batch_rolls_back_and_retries(self):
        participants = self.create_participants(self.contest, 3)
        job = self.process(self.cancel(), batch_size=1)
        participants[1].refresh_from_db()

        def failing_processor(**kwargs):
            notify_contest_canceled(participation=participants[1])
            raise RuntimeError("Simulated cancellation batch failure")

        with patch(f"{SERVICE_PATH}.process_contest_cancellation_notifications", side_effect=failing_processor):
            with self.assertLogs(SERVICE_PATH, level="ERROR"):
                failed = self.process(job, batch_size=2)
        self.assertEqual(failed.status, Status.FAILED)
        self.assertEqual(failed.consecutive_failures, 1)
        self.assertEqual(failed.last_error, "RuntimeError")
        self.assert_progress(failed, processed=1, created=1, cursor=participants[0].pk)
        self.assertEqual(Notification.objects.count(), 1)
        self.make_due(failed)
        recovered = self.process(failed, batch_size=2)
        self.assertEqual(recovered.status, Status.COMPLETED)
        self.assertEqual(recovered.attempts, 3)
        self.assertEqual(recovered.consecutive_failures, 0)
        self.assertEqual(recovered.last_error, "")
        self.assert_progress(recovered, processed=3, created=3, cursor=participants[-1].pk)
        self.assertEqual(Notification.objects.count(), 3)

    def test_cancellation_preserves_completed_closure_job(self):
        self.contest = create_closed_contest()
        job = create_completed_notification_job(contest=self.contest)
        snapshot = Job.objects.filter(pk=job.pk).values().get()
        self.cancel()
        self.process(job)
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), snapshot)
