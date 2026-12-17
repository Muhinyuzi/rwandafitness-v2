from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import (
    IntegrityError,
    close_old_connections,
    connection,
    connections,
    transaction,
)
from django.test import (
    TestCase,
    TransactionTestCase,
    override_settings,
    skipUnlessDBFeature,
)
from django.utils import timezone

from contests import tasks

from contests.models import (
    Contest,
    ContestNotificationJob,
    ContestReconciliationCursor,
    Participation,
)

from contests.services.cancellation import cancel_contest

from contests.services.reconciliation import (
    MAX_RECONCILIATION_BATCH_SIZE,
    get_locked_reconciliation_cursor,
    get_reconciliation_batch_ids,
    validate_reconciliation_batch_size,
    validate_reconciliation_scope,
)

from notifications.models import Notification

from .factories import (
    create_admin,
    create_completed_notification_job,
    create_closed_contest,
    create_expired_contest,
    create_open_contest,
    create_eligible_participation,
    create_notification_job,
)


# =========================================================
# CONSTANTS
# =========================================================

Cursor = ContestReconciliationCursor

Scope = Cursor.Scope

Job = ContestNotificationJob

TASK_PATH = "contests.tasks"


# =========================================================
# SHARED SETTINGS
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=True,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class ReconciliationTestCase(TestCase):

    def make_contests(self, count=5):

        return [
            create_expired_contest()
            for _ in range(count)
        ]

    def get_cursor(self, scope):

        return Cursor.objects.get(
            scope=scope,
        )

    def select_batch(
        self,
        queryset=None,
        *,
        scope=Scope.CONTEST_CLOSURE,
        batch_size=2,
    ):

        if queryset is None:

            queryset = Contest.objects.all()

        return get_reconciliation_batch_ids(
            queryset,
            scope=scope,
            batch_size=batch_size,
        )


# =========================================================
# INPUT VALIDATION
# =========================================================

class ReconciliationValidationTests(
    ReconciliationTestCase,
):

    def test_all_declared_scopes_are_valid(self):

        self.assertEqual(
            len(Scope.values),
            12,
        )

        for scope in Scope.values:

            with self.subTest(scope=scope):

                validate_reconciliation_scope(scope)

    def test_invalid_scopes_are_rejected(self):

        invalid_scopes = (
            None,
            True,
            False,
            1,
            1.0,
            "",
            "unknown",
            " contest_closure ",
            "CONTEST_CLOSURE",
            [],
            {},
        )

        for scope in invalid_scopes:

            with self.subTest(scope=scope):

                with self.assertRaises(
                    ValidationError,
                ) as error:

                    validate_reconciliation_scope(
                        scope,
                    )

                self.assertEqual(
                    error.exception.code,
                    "invalid_reconciliation_scope",
                )

    def test_valid_batch_size_boundaries(self):

        for batch_size in (
            1,
            100,
            MAX_RECONCILIATION_BATCH_SIZE,
        ):

            with self.subTest(
                batch_size=batch_size,
            ):

                validate_reconciliation_batch_size(
                    batch_size,
                )

    def test_invalid_batch_sizes_are_rejected(self):

        invalid_sizes = (
            None,
            True,
            False,
            0,
            -1,
            2001,
            1.0,
            100.0,
            1.5,
            "100",
            [],
            {},
        )

        for batch_size in invalid_sizes:

            with self.subTest(
                batch_size=batch_size,
            ):

                with self.assertRaises(
                    ValidationError,
                ) as error:

                    validate_reconciliation_batch_size(
                        batch_size,
                    )

                self.assertEqual(
                    error.exception.code,
                    "invalid_batch_size",
                )

    def test_invalid_scope_does_not_create_cursor(self):

        with self.assertRaises(
            ValidationError,
        ) as error:

            self.select_batch(
                scope="invalid",
            )

        self.assertEqual(
            error.exception.code,
            "invalid_reconciliation_scope",
        )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_invalid_batch_does_not_create_cursor(self):

        with self.assertRaises(
            ValidationError,
        ) as error:

            self.select_batch(
                batch_size=True,
            )

        self.assertEqual(
            error.exception.code,
            "invalid_batch_size",
        )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_invalid_batch_preserves_existing_cursor(self):

        cursor = Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
            last_processed_id=123,
        )

        original_updated_at = cursor.updated_at

        with self.assertRaises(
            ValidationError,
        ):

            self.select_batch(
                batch_size=0,
            )

        cursor.refresh_from_db()

        self.assertEqual(
            cursor.last_processed_id,
            123,
        )

        self.assertEqual(
            cursor.updated_at,
            original_updated_at,
        )


# =========================================================
# CURSOR MODEL INTEGRITY
# =========================================================

class ReconciliationCursorModelTests(
    ReconciliationTestCase,
):

    def test_default_cursor_position_is_zero(self):

        cursor = Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
        )

        self.assertEqual(
            cursor.last_processed_id,
            0,
        )

    def test_scope_must_be_unique(self):

        Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
        )

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                Cursor.objects.create(
                    scope=Scope.CONTEST_CLOSURE,
                )

        self.assertEqual(
            Cursor.objects.count(),
            1,
        )

    def test_database_rejects_invalid_scope(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                Cursor.objects.create(
                    scope="invalid",
                )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_database_rejects_negative_position(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                Cursor.objects.create(
                    scope=Scope.CONTEST_CLOSURE,
                    last_processed_id=-1,
                )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_all_scopes_have_independent_records(self):

        for index, scope in enumerate(
            Scope.values,
            start=1,
        ):

            Cursor.objects.create(
                scope=scope,
                last_processed_id=index,
            )

        self.assertEqual(
            Cursor.objects.count(),
            12,
        )

        for index, scope in enumerate(
            Scope.values,
            start=1,
        ):

            self.assertEqual(
                self.get_cursor(
                    scope,
                ).last_processed_id,
                index,
            )


# =========================================================
# CURSOR LOCKING
# =========================================================

class ReconciliationCursorLockTests(
    ReconciliationTestCase,
):

    def test_locked_cursor_is_created_when_missing(self):

        with transaction.atomic():

            cursor = get_locked_reconciliation_cursor(
                scope=Scope.CONTEST_CLOSURE,
            )

        self.assertEqual(
            cursor.scope,
            Scope.CONTEST_CLOSURE,
        )

        self.assertEqual(
            cursor.last_processed_id,
            0,
        )

        self.assertEqual(
            Cursor.objects.count(),
            1,
        )

    def test_locked_cursor_preserves_existing_position(self):

        original = Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
            last_processed_id=100,
        )

        with transaction.atomic():

            cursor = get_locked_reconciliation_cursor(
                scope=Scope.CONTEST_CLOSURE,
            )

        self.assertEqual(
            cursor.pk,
            original.pk,
        )

        self.assertEqual(
            cursor.last_processed_id,
            100,
        )

    def test_repeated_lock_does_not_duplicate_cursor(self):

        with transaction.atomic():

            first = get_locked_reconciliation_cursor(
                scope=Scope.CONTEST_CLOSURE,
            )

            second = get_locked_reconciliation_cursor(
                scope=Scope.CONTEST_CLOSURE,
            )

        self.assertEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            Cursor.objects.count(),
            1,
        )


# =========================================================
# CIRCULAR PAGINATION
# =========================================================

class ReconciliationPaginationTests(
    ReconciliationTestCase,
):

    def test_first_batch_uses_primary_key_order(self):

        contests = self.make_contests(3)

        result = self.select_batch(
            Contest.objects.order_by("-pk"),
        )

        self.assertEqual(
            result,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

    def test_first_batch_persists_last_identifier(self):

        contests = self.make_contests(3)

        self.select_batch()

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            contests[1].pk,
        )

    def test_next_batch_continues_after_cursor(self):

        contests = self.make_contests(5)

        first = self.select_batch()

        second = self.select_batch()

        self.assertEqual(
            first,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

        self.assertEqual(
            second,
            [
                contests[2].pk,
                contests[3].pk,
            ],
        )

    def test_last_partial_batch_does_not_wrap_immediately(self):

        contests = self.make_contests(5)

        self.select_batch()

        self.select_batch()

        result = self.select_batch()

        self.assertEqual(
            result,
            [contests[4].pk],
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            contests[4].pk,
        )

    def test_next_cycle_wraps_to_beginning(self):

        contests = self.make_contests(3)

        self.select_batch()

        self.select_batch()

        result = self.select_batch()

        self.assertEqual(
            result,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

    def test_exact_batch_boundary_wraps_correctly(self):

        contests = self.make_contests(4)

        first = self.select_batch()

        second = self.select_batch()

        third = self.select_batch()

        self.assertEqual(
            first,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

        self.assertEqual(
            second,
            [
                contests[2].pk,
                contests[3].pk,
            ],
        )

        self.assertEqual(
            third,
            first,
        )

    def test_empty_queryset_returns_empty_list(self):

        result = self.select_batch()

        self.assertEqual(
            result,
            [],
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            0,
        )

    def test_empty_queryset_resets_existing_cursor(self):

        Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
            last_processed_id=999999,
        )

        result = self.select_batch(
            Contest.objects.none(),
        )

        self.assertEqual(
            result,
            [],
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            0,
        )

    def test_cursor_beyond_all_candidates_wraps(self):

        contests = self.make_contests(3)

        Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
            last_processed_id=contests[-1].pk + 1000,
        )

        result = self.select_batch()

        self.assertEqual(
            result,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

    def test_queryset_filters_are_preserved(self):

        expired = create_expired_contest()

        create_open_contest()

        create_closed_contest()

        result = self.select_batch(
            Contest.objects.filter(
                status=Contest.Status.PUBLISHED,
                ends_at__lte=timezone.now(),
            ),
        )

        self.assertEqual(
            result,
            [expired.pk],
        )

    def test_duplicate_queryset_rows_are_removed(self):

        contest = create_open_contest()

        create_eligible_participation(
            contest=contest,
        )

        create_eligible_participation(
            contest=contest,
        )

        queryset = Contest.objects.filter(
            pk=contest.pk,
        )

        # A UNION ALL intentionally introduces duplicate
        # primary keys. Use a relational join instead,
        # because Django cannot filter after UNION.

        participation_field = (
            Participation._meta.get_field("contest")
        )

        related_query_name = (
            participation_field.related_query_name()
        )

        queryset = queryset.filter(
            **{
                f"{related_query_name}__isnull": False,
            },
        )

        self.assertEqual(
            queryset.count(),
            2,
        )

        result = self.select_batch(
            queryset,
            batch_size=10,
        )

        self.assertEqual(
            result,
            [contest.pk],
        )

    def test_removed_candidates_do_not_block_progress(self):

        contests = self.make_contests(4)

        self.select_batch()

        Contest.objects.filter(
            pk__in=[
                contests[0].pk,
                contests[1].pk,
            ],
        ).update(
            status=Contest.Status.CANCELED,
        )

        result = self.select_batch(
            Contest.objects.filter(
                status=Contest.Status.PUBLISHED,
            ),
        )

        self.assertEqual(
            result,
            [
                contests[2].pk,
                contests[3].pk,
            ],
        )

    def test_new_candidate_after_cursor_is_selected(self):

        contests = self.make_contests(2)

        self.select_batch()

        new_contest = create_expired_contest()

        self.assertGreater(
            new_contest.pk,
            contests[-1].pk,
        )

        result = self.select_batch()

        self.assertEqual(
            result,
            [new_contest.pk],
        )

    def test_candidate_before_cursor_recovers_after_wrap(self):

        first = create_expired_contest()

        second = create_expired_contest()

        third = create_expired_contest()

        queryset = Contest.objects.filter(
            status=Contest.Status.PUBLISHED,
        )

        Contest.objects.filter(
            pk=first.pk,
        ).update(
            status=Contest.Status.CANCELED,
        )

        result = self.select_batch(
            queryset,
        )

        self.assertEqual(
            result,
            [second.pk, third.pk],
        )

        Contest.objects.filter(
            pk=first.pk,
        ).update(
            status=Contest.Status.PUBLISHED,
        )

        result = self.select_batch(
            queryset,
        )

        self.assertEqual(
            result,
            [first.pk, second.pk],
        )

    def test_single_candidate_can_be_retried(self):

        contest = create_expired_contest()

        first = self.select_batch()

        second = self.select_batch()

        self.assertEqual(
            first,
            [contest.pk],
        )

        self.assertEqual(
            second,
            first,
        )


# =========================================================
# SCOPE ISOLATION
# =========================================================

class ReconciliationScopeIsolationTests(
    ReconciliationTestCase,
):

    def test_different_scopes_start_independently(self):

        contests = self.make_contests(4)

        self.select_batch(
            scope=Scope.CONTEST_CLOSURE,
        )

        self.select_batch(
            scope=Scope.CONTEST_CLOSURE,
        )

        result = self.select_batch(
            scope=Scope.CLOSURE_JOBS,
        )

        self.assertEqual(
            result,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            contests[3].pk,
        )

    def test_all_scopes_progress_independently(self):

        contests = self.make_contests(3)

        for scope in Scope.values:

            result = self.select_batch(
                scope=scope,
                batch_size=1,
            )

            self.assertEqual(
                result,
                [contests[0].pk],
            )

        self.select_batch(
            scope=Scope.JOB_DISPATCH,
            batch_size=1,
        )

        for scope in Scope.values:

            with self.subTest(scope=scope):

                expected = (
                    contests[1].pk
                    if scope == Scope.JOB_DISPATCH
                    else contests[0].pk
                )

                self.assertEqual(
                    self.get_cursor(
                        scope,
                    ).last_processed_id,
                    expected,
                )

    def test_empty_scope_does_not_reset_other_scope(self):

        contest = create_expired_contest()

        self.select_batch(
            scope=Scope.CONTEST_CLOSURE,
        )

        self.select_batch(
            Contest.objects.none(),
            scope=Scope.CLOSURE_JOBS,
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            contest.pk,
        )

        self.assertEqual(
            self.get_cursor(
                Scope.CLOSURE_JOBS,
            ).last_processed_id,
            0,
        )


# =========================================================
# TRANSACTIONAL ROLLBACK
# =========================================================

class ReconciliationRollbackTests(
    ReconciliationTestCase,
):

    def test_outer_rollback_removes_new_cursor(self):

        self.make_contests(3)

        with self.assertRaises(RuntimeError):

            with transaction.atomic():

                self.select_batch()

                raise RuntimeError(
                    "Simulated rollback",
                )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_outer_rollback_restores_existing_cursor(self):

        contests = self.make_contests(4)

        self.select_batch()

        with self.assertRaises(RuntimeError):

            with transaction.atomic():

                self.select_batch()

                raise RuntimeError(
                    "Simulated rollback",
                )

        self.assertEqual(
            self.get_cursor(
                Scope.CONTEST_CLOSURE,
            ).last_processed_id,
            contests[1].pk,
        )

        result = self.select_batch()

        self.assertEqual(
            result,
            [
                contests[2].pk,
                contests[3].pk,
            ],
        )

    def test_cursor_save_failure_rolls_back_creation(self):

        self.make_contests(2)

        original_save = Cursor.save

        def failing_save(instance, *args, **kwargs):

            if kwargs.get("update_fields"):

                raise RuntimeError(
                    "Cursor update failed",
                )

            return original_save(
                instance,
                *args,
                **kwargs,
            )

        with patch.object(
            Cursor,
            "save",
            new=failing_save,
        ):

            with self.assertRaises(RuntimeError):

                self.select_batch()

        self.assertFalse(
            Cursor.objects.exists(),
        )


# =========================================================
# ANTI-STARVATION INTEGRATION
# =========================================================

class ReconciliationAntiStarvationTests(
    ReconciliationTestCase,
):

    def run_closure(self):

        tasks.close_expired_contests(
            timestamp=int(
                timezone.now().timestamp(),
            ),
        )

    def run_dispatcher(self):

        tasks.dispatch_contest_jobs(
            timestamp=int(
                timezone.now().timestamp(),
            ),
        )

    def run_reconciliation(self):

        tasks.reconcile_individual_notifications(
            timestamp=int(
                timezone.now().timestamp(),
            ),
        )

    def test_failed_closure_does_not_starve_later_contests(self):

        contests = self.make_contests(3)

        first, second, third = contests

        original_close = tasks.close_contest

        def close_with_failure(*, contest_id):

            if contest_id == first.pk:

                raise RuntimeError(
                    "Persistent closure failure",
                )

            return original_close(
                contest_id=contest_id,
            )

        with patch(
            f"{TASK_PATH}.MAX_CONTESTS",
            1,
        ):

            with patch(
                f"{TASK_PATH}.close_contest",
                side_effect=close_with_failure,
            ):

                with self.assertLogs(
                    TASK_PATH,
                    level="ERROR",
                ):

                    for _ in range(3):

                        self.run_closure()

        for contest in contests:

            contest.refresh_from_db()

        self.assertEqual(
            first.status,
            Contest.Status.PUBLISHED,
        )

        self.assertEqual(
            second.status,
            Contest.Status.CLOSED,
        )

        self.assertEqual(
            third.status,
            Contest.Status.CLOSED,
        )

        # Once the failure disappears, the next cycle
        # must recover the first contest.

        self.run_closure()

        first.refresh_from_db()

        self.assertEqual(
            first.status,
            Contest.Status.CLOSED,
        )

    def test_failed_job_creation_does_not_starve_later_contests(self):

        first = create_closed_contest()

        second = create_closed_contest()

        third = create_closed_contest()

        original_create = tasks.create_notification_job

        def create_with_failure(
            *,
            contest_id,
            job_type,
        ):

            if contest_id == first.pk:

                raise RuntimeError(
                    "Persistent job creation failure",
                )

            return original_create(
                contest_id=contest_id,
                job_type=job_type,
            )

        with patch(
            f"{TASK_PATH}.MAX_CONTESTS",
            1,
        ):

            with patch(
                f"{TASK_PATH}.create_notification_job",
                side_effect=create_with_failure,
            ):

                with self.assertLogs(
                    TASK_PATH,
                    level="ERROR",
                ):

                    for _ in range(3):

                        tasks.reconcile_collective_jobs()

        self.assertFalse(
            Job.objects.filter(
                contest=first,
            ).exists(),
        )

        for contest in (second, third):

            self.assertTrue(
                Job.objects.filter(
                    contest=contest,
                    job_type=Job.JobType.CLOSURE,
                ).exists(),
            )

        tasks.reconcile_collective_jobs()

        self.assertTrue(
            Job.objects.filter(
                contest=first,
                job_type=Job.JobType.CLOSURE,
            ).exists(),
        )

    def test_failed_enqueue_does_not_starve_later_jobs(self):

        jobs = [
            create_notification_job(
                contest=create_closed_contest(),
            )
            for _ in range(3)
        ]

        first, second, third = jobs

        attempted = []

        def enqueue_with_failure(*, job_id):

            attempted.append(job_id)

            if job_id == first.pk:

                raise RuntimeError(
                    "Persistent enqueue failure",
                )

        with patch(
            f"{TASK_PATH}.MAX_JOBS",
            1,
        ):

            with patch(
                f"{TASK_PATH}.enqueue_contest_notification_job",
                side_effect=enqueue_with_failure,
            ):

                with self.assertLogs(
                    TASK_PATH,
                    level="ERROR",
                ):

                    for _ in range(4):

                        self.run_dispatcher()

        self.assertEqual(
            attempted,
            [
                first.pk,
                second.pk,
                third.pk,
                first.pk,
            ],
        )

    def test_failed_participation_does_not_starve_later_records(self):

        contest = create_open_contest()

        participations = [
            create_eligible_participation(
                contest=contest,
            )
            for _ in range(3)
        ]

        first, second, third = participations

        original_send = (
            tasks.send_participation_notification
        )

        def send_with_failure(
            *,
            participation_id,
        ):

            if participation_id == first.pk:

                raise RuntimeError(
                    "Persistent notification failure",
                )

            return original_send(
                participation_id=participation_id,
            )

        with patch(
            f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE",
            1,
        ):

            with patch(
                f"{TASK_PATH}.send_participation_notification",
                side_effect=send_with_failure,
            ):

                with self.assertLogs(
                    TASK_PATH,
                    level="ERROR",
                ):

                    for _ in range(3):

                        self.run_reconciliation()

        def notification_exists(participation):

            return Notification.objects.filter(
                deduplication_key=(
                    f"contest:{contest.pk}:"
                    f"participation:{participation.pk}"
                ),
            ).exists()

        self.assertFalse(
            notification_exists(first),
        )

        self.assertTrue(
            notification_exists(second),
        )

        self.assertTrue(
            notification_exists(third),
        )

        self.run_reconciliation()

        self.assertTrue(
            notification_exists(first),
        )

    def test_unexpected_handler_failure_does_not_stop_batch(self):

        attempted = []

        def handler(*, item_id):

            attempted.append(item_id)

            if item_id == 1:

                raise RuntimeError(
                    "Unexpected handler failure",
                )

        with self.assertLogs(
            TASK_PATH,
            level="ERROR",
        ) as logs:

            tasks.run_reconciliation_batch(
                scope=Scope.PARTICIPATION,
                item_ids=[1, 2, 3],
                handler=handler,
                identifier_name="item_id",
            )

        self.assertEqual(
            attempted,
            [1, 2, 3],
        )

        self.assertTrue(
            any(
                "item_id=1" in message
                for message in logs.output
            ),
        )

    def test_reserved_but_unprocessed_batch_is_recovered(self):

        contests = self.make_contests(3)

        first = self.select_batch()

        # Simulate a worker stopping after reservation,
        # before processing any selected candidate.

        second = self.select_batch()

        recovered = self.select_batch()

        self.assertEqual(
            first,
            [
                contests[0].pk,
                contests[1].pk,
            ],
        )

        self.assertEqual(
            second,
            [contests[2].pk],
        )

        self.assertEqual(
            recovered,
            first,
        )


# =========================================================
# REAL TRANSACTIONS AND CONCURRENCY
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class ReconciliationConcurrencyTests(
    TransactionTestCase,
):

    def setUp(self):

        self.contests = [
            create_expired_contest()
            for _ in range(4)
        ]

    def test_cursor_lock_requires_active_transaction(self):

        self.assertFalse(
            connection.in_atomic_block,
        )

        with self.assertRaisesMessage(
            RuntimeError,
            "Reconciliation cursor locking requires "
            "an active transaction.",
        ):

            get_locked_reconciliation_cursor(
                scope=Scope.CONTEST_CLOSURE,
            )

        self.assertFalse(
            Cursor.objects.exists(),
        )

    def test_cursor_position_survives_connection_reopen(self):

        first = get_reconciliation_batch_ids(
            Contest.objects.all(),
            scope=Scope.CONTEST_CLOSURE,
            batch_size=2,
        )

        connection.close()

        second = get_reconciliation_batch_ids(
            Contest.objects.all(),
            scope=Scope.CONTEST_CLOSURE,
            batch_size=2,
        )

        self.assertEqual(
            first,
            [
                self.contests[0].pk,
                self.contests[1].pk,
            ],
        )

        self.assertEqual(
            second,
            [
                self.contests[2].pk,
                self.contests[3].pk,
            ],
        )

    def select_concurrent_batches(
        self,
        *,
        scopes,
    ):

        barrier = Barrier(2)

        def worker(scope):

            close_old_connections()

            try:

                with connection.cursor() as cursor:

                    cursor.execute(
                        "SET lock_timeout = '5s'",
                    )

                    cursor.execute(
                        "SET statement_timeout = '10s'",
                    )

                barrier.wait(
                    timeout=10,
                )

                return get_reconciliation_batch_ids(
                    Contest.objects.all(),
                    scope=scope,
                    batch_size=2,
                )

            finally:

                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=2,
        ) as executor:

            futures = [
                executor.submit(
                    worker,
                    scope,
                )
                for scope in scopes
            ]

            return [
                future.result(
                    timeout=20,
                )
                for future in futures
            ]

    @skipUnlessDBFeature(
        "has_select_for_update",
    )
    def test_concurrent_existing_cursor_reserves_distinct_batches(self):

        if connection.vendor != "postgresql":

            self.skipTest(
                "PostgreSQL concurrency test",
            )

        Cursor.objects.create(
            scope=Scope.CONTEST_CLOSURE,
        )

        first, second = self.select_concurrent_batches(
            scopes=[
                Scope.CONTEST_CLOSURE,
                Scope.CONTEST_CLOSURE,
            ],
        )

        expected = [
            contest.pk
            for contest in self.contests
        ]

        self.assertEqual(
            len(first),
            2,
        )

        self.assertEqual(
            len(second),
            2,
        )

        self.assertFalse(
            set(first) & set(second),
        )

        self.assertEqual(
            sorted(first + second),
            expected,
        )

        cursor = Cursor.objects.get(
            scope=Scope.CONTEST_CLOSURE,
        )

        self.assertEqual(
            cursor.last_processed_id,
            expected[-1],
        )

    @skipUnlessDBFeature(
        "has_select_for_update",
    )
    def test_concurrent_cursor_creation_is_safe(self):

        if connection.vendor != "postgresql":

            self.skipTest(
                "PostgreSQL concurrency test",
            )

        self.assertFalse(
            Cursor.objects.exists(),
        )

        first, second = self.select_concurrent_batches(
            scopes=[
                Scope.CONTEST_CLOSURE,
                Scope.CONTEST_CLOSURE,
            ],
        )

        self.assertEqual(
            Cursor.objects.count(),
            1,
        )

        self.assertEqual(
            len(first),
            2,
        )

        self.assertEqual(
            len(second),
            2,
        )

        self.assertFalse(
            set(first) & set(second),
        )

        self.assertEqual(
            sorted(first + second),
            [
                contest.pk
                for contest in self.contests
            ],
        )

    @skipUnlessDBFeature(
        "has_select_for_update",
    )
    def test_concurrent_different_scopes_remain_independent(self):

        if connection.vendor != "postgresql":

            self.skipTest(
                "PostgreSQL concurrency test",
            )

        first, second = self.select_concurrent_batches(
            scopes=[
                Scope.CONTEST_CLOSURE,
                Scope.CLOSURE_JOBS,
            ],
        )

        expected = [
            self.contests[0].pk,
            self.contests[1].pk,
        ]

        self.assertEqual(
            first,
            expected,
        )

        self.assertEqual(
            second,
            expected,
        )

        self.assertEqual(
            Cursor.objects.count(),
            2,
        )

        for scope in (
            Scope.CONTEST_CLOSURE,
            Scope.CLOSURE_JOBS,
        ):

            cursor = Cursor.objects.get(
                scope=scope,
            )

            self.assertEqual(
                cursor.last_processed_id,
                expected[-1],
            )

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_cancellation_scopes_reserve_distinct_batches(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL concurrency test")

        expected = [contest.pk for contest in self.contests]
        for scope in (Scope.CANCELLATION_JOBS, Scope.CANCELLATION_NOTIFICATION):
            with self.subTest(scope=scope):
                first, second = self.select_concurrent_batches(scopes=[scope, scope])
                self.assertEqual(len(first), 2)
                self.assertEqual(len(second), 2)
                self.assertFalse(set(first) & set(second))
                self.assertEqual(sorted(first + second), expected)
                self.assertEqual(Cursor.objects.filter(scope=scope).count(), 1)
                self.assertEqual(Cursor.objects.get(scope=scope).last_processed_id, expected[-1])

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_cancellation_scopes_remain_independent(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL concurrency test")

        scopes = [Scope.CANCELLATION_JOBS, Scope.CANCELLATION_NOTIFICATION]
        first, second = self.select_concurrent_batches(scopes=scopes)
        expected = [contest.pk for contest in self.contests[:2]]
        self.assertEqual(first, expected)
        self.assertEqual(second, expected)
        self.assertEqual(Cursor.objects.count(), 2)
        for scope in scopes:
            self.assertEqual(Cursor.objects.get(scope=scope).last_processed_id, expected[-1])


# =========================================================
# CANCELLATION RECONCILIATION
# =========================================================

class CancellationReconciliationTests(ReconciliationTestCase):

    def make_canceled_contest(self):
        contest = create_open_contest()
        return cancel_contest(
            contest_id=contest.pk,
            operator=create_admin(),
            reason="Internal cancellation reason",
        )

    def cancellation_key(self, participation):
        return (
            f"contest:{participation.contest_id}:"
            f"canceled:user:{participation.user_id}"
        )

    def cancellation_notification_exists(self, participation):
        return Notification.objects.filter(
            user_id=participation.user_id,
            notification_type="contest_canceled",
            deduplication_key=self.cancellation_key(participation),
        ).exists()

    def run_reconciliation(self):
        tasks.reconcile_individual_notifications(
            timestamp=int(timezone.now().timestamp()),
        )

    def test_failed_cancellation_job_does_not_starve_later_contests(self):
        contests = [self.make_canceled_contest() for _ in range(3)]
        first, second, third = contests
        jobs = Job.objects.filter(
            contest_id__in=[contest.pk for contest in contests],
            job_type=Job.JobType.CANCELLATION,
        )
        jobs.delete()
        original_create = tasks.create_notification_job

        def create_with_failure(*, contest_id, job_type):
            if contest_id == first.pk and job_type == Job.JobType.CANCELLATION:
                raise RuntimeError("Persistent cancellation job failure")
            return original_create(contest_id=contest_id, job_type=job_type)

        with patch(f"{TASK_PATH}.MAX_CONTESTS", 1):
            with patch(f"{TASK_PATH}.create_notification_job", side_effect=create_with_failure):
                with self.assertLogs(TASK_PATH, level="ERROR"):
                    for _ in range(3):
                        tasks.reconcile_collective_jobs()

        self.assertFalse(jobs.filter(contest=first).exists())
        for contest in (second, third):
            self.assertEqual(jobs.filter(contest=contest).count(), 1)
        tasks.reconcile_collective_jobs()
        self.assertEqual(jobs.filter(contest=first).count(), 1)
        tasks.reconcile_collective_jobs()
        self.assertEqual(jobs.count(), 3)

    def test_failed_cancellation_notification_does_not_starve_later_participants(self):
        contest = create_open_contest()
        participations = [create_eligible_participation(contest=contest) for _ in range(3)]
        first, second, third = participations
        contest = cancel_contest(
            contest_id=contest.pk,
            operator=create_admin(),
            reason="Internal cancellation reason",
        )
        Job.objects.filter(contest=contest, job_type=Job.JobType.CANCELLATION).delete()
        job = create_completed_notification_job(contest=contest, job_type=Job.JobType.CANCELLATION)
        original_notify = tasks.notify_contest_canceled

        def notify_with_failure(*, participation):
            if participation.pk == first.pk:
                raise RuntimeError("Persistent cancellation notification failure")
            return original_notify(participation=participation)

        with patch(f"{TASK_PATH}.RECONCILIATION_BATCH_SIZE", 1):
            with patch(f"{TASK_PATH}.notify_contest_canceled", side_effect=notify_with_failure):
                with self.assertLogs(TASK_PATH, level="ERROR"):
                    for _ in range(3):
                        self.run_reconciliation()

        self.assertFalse(self.cancellation_notification_exists(first))
        self.assertTrue(self.cancellation_notification_exists(second))
        self.assertTrue(self.cancellation_notification_exists(third))
        self.run_reconciliation()
        for participation in participations:
            self.assertTrue(self.cancellation_notification_exists(participation))
        self.run_reconciliation()
        self.assertEqual(Notification.objects.filter(
            notification_type="contest_canceled",
            deduplication_key__startswith=f"contest:{contest.pk}:",
        ).count(), 3)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.COMPLETED)

    def test_cancellation_scopes_progress_independently(self):
        contests = [create_open_contest() for _ in range(3)]
        participations = [create_eligible_participation(contest=contest) for contest in contests]
        operator = create_admin()
        for contest in contests:
            cancel_contest(contest_id=contest.pk, operator=operator, reason="Test cancellation")
        contest_queryset = Contest.objects.filter(status=Contest.Status.CANCELED)
        participation_queryset = Participation.objects.filter(contest__status=Contest.Status.CANCELED)
        first_jobs = self.select_batch(contest_queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        first_notifications = self.select_batch(participation_queryset, scope=Scope.CANCELLATION_NOTIFICATION, batch_size=1)
        self.assertEqual(first_jobs, [contests[0].pk, contests[1].pk])
        self.assertEqual(first_notifications, [participations[0].pk])
        second_jobs = self.select_batch(contest_queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        self.assertEqual(second_jobs, [contests[2].pk])
        self.assertEqual(self.get_cursor(Scope.CANCELLATION_JOBS).last_processed_id, contests[2].pk)
        self.assertEqual(self.get_cursor(Scope.CANCELLATION_NOTIFICATION).last_processed_id, participations[0].pk)
        second_notifications = self.select_batch(participation_queryset, scope=Scope.CANCELLATION_NOTIFICATION, batch_size=1)
        self.assertEqual(second_notifications, [participations[1].pk])

    def test_reserved_cancellation_batches_are_recovered(self):
        contests = [self.make_canceled_contest() for _ in range(3)]
        queryset = Contest.objects.filter(status=Contest.Status.CANCELED)
        first = self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        second = self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        recovered = self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        self.assertEqual(first, [contests[0].pk, contests[1].pk])
        self.assertEqual(second, [contests[2].pk])
        self.assertEqual(recovered, first)

    def test_cancellation_cursor_rollback_preserves_position(self):
        contests = [self.make_canceled_contest() for _ in range(4)]
        queryset = Contest.objects.filter(status=Contest.Status.CANCELED)
        self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
                raise RuntimeError("Simulated transaction failure")
        self.assertEqual(self.get_cursor(Scope.CANCELLATION_JOBS).last_processed_id, contests[1].pk)
        recovered = self.select_batch(queryset, scope=Scope.CANCELLATION_JOBS, batch_size=2)
        self.assertEqual(recovered, [contests[2].pk, contests[3].pk])
