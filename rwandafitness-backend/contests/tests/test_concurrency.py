from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Barrier
from time import monotonic, sleep
from unittest import skipUnless
from unittest.mock import Mock

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import (
    connection,
    connections,
    close_old_connections,
    transaction,
)
from django.test import (
    RequestFactory,
    TransactionTestCase,
    override_settings,
)

from contests.models import (
    Contest,
    ContestDraw,
    ContestNotificationJob,
    Participation,
    Winner,
    Prize,
    Question,
    PrizeTranslation,
    QuestionTranslation,
    ChoiceTranslation,
    Sponsor,
)

from contests.services.closure import close_contest
from contests.services.draw import perform_contest_draw
from contests.services.participation import submit_quiz_participation
from contests.services.replacement import perform_replacement_draw
from contests.services.results import finalize_contest_results
from contests.services.publication import publish_contest
from contests.services.cancellation import cancel_contest

from contests.services.notification_jobs import (
    create_notification_job,
    process_notification_job,
)

from notifications.models import Notification

from .factories import (
    create_admin,
    create_user,
    create_quiz,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_prize,
    create_draw,
    create_eligible_participation,
    create_published_winner,
    create_disqualified_winner,
    create_contest_translation,
    create_contest_sponsor,
)


Job = ContestNotificationJob


@skipUnless(
    connection.vendor == 'postgresql',
    'PostgreSQL locking required',
)
@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class ContestConcurrencyTests(TransactionTestCase):

    # =====================================================
    # CONCURRENCY HELPERS
    # =====================================================

    def race(self, operation):
        barrier = Barrier(2, timeout=15)

        def worker():
            close_old_connections()

            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SET lock_timeout = '10s'"
                    )

                    cursor.execute(
                        "SET statement_timeout = '20s'"
                    )

                barrier.wait()

                try:
                    return ('ok', operation().pk)

                except ValidationError as exc:
                    return (
                        'error',
                        getattr(exc, 'code', None),
                    )

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=2,
        ) as executor:

            futures = [
                executor.submit(worker)
                for _ in range(2)
            ]

            return [
                future.result(timeout=45)
                for future in futures
            ]

    def operator(self, pk):
        return get_user_model().objects.get(pk=pk)

    def assert_one_success(self, results, error):
        self.assertEqual(
            sum(
                status == 'ok'
                for status, _ in results
            ),
            1,
            results,
        )

        self.assertIn(
            ('error', error),
            results,
        )

    def admin_request(self, operator_id):
        request = RequestFactory().post('/admin/')
        request.user = self.operator(operator_id)

        return request

    # =====================================================
    # PUBLICATION FIXTURE
    # =====================================================

    def create_publishable_contest(self, question_count=5):
        quiz = create_quiz(
            status=Contest.Status.DRAFT,
            question_count=question_count,
        )

        contest = quiz['contest']
        prize = quiz['prize']

        create_contest_sponsor(
            contest=contest,
        )

        create_contest_translation(
            contest=contest,
            language='rw',
        )

        for language in ('en', 'rw'):
            PrizeTranslation.objects.update_or_create(
                prize=prize,
                language=language,
                defaults={
                    'name': prize.name,
                    'description': prize.description,
                },
            )

        for question in quiz['questions']:

            for language in ('en', 'rw'):
                QuestionTranslation.objects.update_or_create(
                    question=question,
                    language=language,
                    defaults={
                        'text': question.text,
                        'explanation': question.explanation,
                    },
                )

            for choice in question.choices.all():

                for language in ('en', 'rw'):
                    ChoiceTranslation.objects.update_or_create(
                        choice=choice,
                        language=language,
                        defaults={
                            'text': choice.text,
                        },
                    )

        return quiz

    # =====================================================
    # POSTGRESQL LOCK VERIFICATION
    # =====================================================

    def wait_until_blocked(
        self,
        worker_pid,
        blocker_pid,
    ):
        deadline = monotonic() + 5

        while monotonic() < deadline:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT %s = ANY(pg_blocking_pids(%s))
                    """,
                    [
                        blocker_pid,
                        worker_pid,
                    ],
                )

                if cursor.fetchone()[0]:
                    return

            sleep(0.05)

        self.fail(
            'The administrative operation did not wait '
            'for the publication transaction lock.'
        )

    def publish_while_admin_waits(
        self,
        contest,
        operation,
    ):
        worker_pids = Queue(maxsize=1)

        def worker():
            close_old_connections()

            try:
                with connection.cursor() as cursor:

                    cursor.execute(
                        "SET lock_timeout = '15s'"
                    )

                    cursor.execute(
                        "SET statement_timeout = '20s'"
                    )

                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    worker_pids.put(
                        cursor.fetchone()[0]
                    )

                try:
                    operation()

                    return 'ok'

                except PermissionDenied:
                    return 'permission_denied'

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=1,
        ) as executor:

            with transaction.atomic():

                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    blocker_pid = cursor.fetchone()[0]

                published = publish_contest(
                    contest_id=contest.pk,
                )

                self.assertEqual(
                    published.status,
                    Contest.Status.PUBLISHED,
                )

                future = executor.submit(worker)

                worker_pid = worker_pids.get(
                    timeout=10,
                )

                self.wait_until_blocked(
                    worker_pid=worker_pid,
                    blocker_pid=blocker_pid,
                )

                self.assertFalse(
                    future.done()
                )

            # Publication committed.
            # The waiting administrative operation
            # must now detect the published status.

            result = future.result(
                timeout=30,
            )

        self.assertEqual(
            result,
            'permission_denied',
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

    # =====================================================
    # DUPLICATE PARTICIPATION
    # =====================================================

    def test_duplicate_participation(self):
        quiz = create_quiz()

        contest = quiz['contest']
        user = create_user()

        answers = {
            question.pk: choice.pk
            for question, choice in zip(
                quiz['questions'],
                quiz['correct_choices'],
            )
        }

        results = self.race(
            lambda: submit_quiz_participation(
                contest_id=contest.pk,
                user=self.operator(user.pk),
                answers=answers,
                accepted_rules=True,
            )
        )

        self.assert_one_success(
            results,
            'already_participated',
        )

        self.assertEqual(
            Participation.objects.filter(
                contest=contest,
                user=user,
            ).count(),
            1,
        )

        self.assertEqual(
            Notification.objects.filter(
                user=user,
                notification_type='contest_participation',
            ).count(),
            1,
        )

    # =====================================================
    # DUPLICATE CLOSURE
    # =====================================================

    def test_duplicate_closure(self):
        contest = create_expired_contest()

        results = self.race(
            lambda: close_contest(
                contest_id=contest.pk,
            )
        )

        self.assertEqual(
            results,
            [('ok', contest.pk)] * 2,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CLOSURE,
            ).count(),
            1,
        )

    # =====================================================
    # DUPLICATE DRAW
    # =====================================================

    def test_duplicate_draw(self):
        contest = create_closed_contest()
        operator = create_admin()

        create_prize(
            contest=contest,
        )

        create_eligible_participation(
            contest=contest,
        )

        results = self.race(
            lambda: perform_contest_draw(
                contest_id=contest.pk,
                performed_by=self.operator(
                    operator.pk,
                ),
            )
        )

        self.assert_one_success(
            results,
            'invalid_contest_status',
        )

        self.assertEqual(
            ContestDraw.objects.filter(
                contest=contest,
            ).count(),
            1,
        )

        self.assertEqual(
            Winner.objects.filter(
                draw__contest=contest,
            ).count(),
            1,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.COMPLETED,
        )

    # =====================================================
    # DUPLICATE REPLACEMENT
    # =====================================================

    def test_duplicate_replacement(self):
        contest = create_completed_contest()
        operator = create_admin()

        draw = create_draw(
            contest=contest,
        )

        prize = create_prize(
            contest=contest,
        )

        old = create_disqualified_winner(
            draw=draw,
            prize=prize,
        )

        create_eligible_participation(
            contest=contest,
        )

        create_eligible_participation(
            contest=contest,
        )

        results = self.race(
            lambda: perform_replacement_draw(
                winner_id=old.pk,
                operator=self.operator(
                    operator.pk,
                ),
                reason='Replacement required',
            )
        )

        self.assert_one_success(
            results,
            'winner_already_replaced',
        )

        self.assertEqual(
            Winner.objects.filter(
                draw=draw,
            ).exclude(
                status=Winner.Status.DISQUALIFIED,
            ).count(),
            1,
        )

        draw.refresh_from_db()

        self.assertEqual(
            len(
                draw.audit_data['replacements']
            ),
            1,
        )

    # =====================================================
    # DUPLICATE FINALIZATION
    # =====================================================

    def test_duplicate_finalization(self):
        contest = create_completed_contest()
        operator = create_admin()

        draw = create_draw(
            contest=contest,
        )

        create_published_winner(
            draw=draw,
        )

        results = self.race(
            lambda: finalize_contest_results(
                contest_id=contest.pk,
                operator=self.operator(
                    operator.pk,
                ),
            )
        )

        self.assertEqual(
            results,
            [('ok', contest.pk)] * 2,
        )

        contest.refresh_from_db()
        draw.refresh_from_db()

        self.assertTrue(
            contest.results_are_finalized
        )

        self.assertEqual(
            draw.audit_data[
                'results_finalization'
            ]['finalized_at'],
            contest.results_finalized_at.isoformat(),
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.RESULTS,
            ).count(),
            1,
        )

    # =====================================================
    # CONCURRENT NOTIFICATION PROCESSING
    # =====================================================

    def test_concurrent_notification_processing(self):
        contest = create_closed_contest()

        for _ in range(3):
            create_eligible_participation(
                contest=contest,
            )

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=Job.JobType.CLOSURE,
        )

        results = self.race(
            lambda: process_notification_job(
                job_id=job.pk,
                batch_size=2,
            )
        )

        self.assertEqual(
            results,
            [('ok', job.pk)] * 2,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(job.attempts, 2)
        self.assertEqual(job.processed_count, 3)
        self.assertEqual(job.created_count, 3)
        self.assertEqual(job.existing_count, 0)
        self.assertEqual(job.skipped_count, 0)

        self.assertEqual(
            Notification.objects.filter(
                notification_type='contest_closed',
                deduplication_key__startswith=(
                    f'contest:{contest.pk}:'
                ),
            ).count(),
            3,
        )

    # =====================================================
    # DUPLICATE PUBLICATION
    # =====================================================

    def test_duplicate_publication(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']

        results = self.race(
            lambda: publish_contest(
                contest_id=contest.pk,
            )
        )

        self.assertEqual(
            sum(
                status == 'ok'
                for status, _ in results
            ),
            1,
            results,
        )

        self.assertEqual(
            sum(
                status == 'error'
                for status, _ in results
            ),
            1,
            results,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.PUBLISHED,
        )

    # =====================================================
    # PUBLICATION VS QUESTION UPDATE
    # =====================================================

    def test_publication_blocks_question_update(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        question = quiz['questions'][0]

        operator = create_admin()

        original_text = question.text
        original_points = question.points

        def operation():
            obj = Question.objects.get(
                pk=question.pk,
            )

            obj.text = 'Unauthorized modification'
            obj.points = 99

            model_admin = admin.site._registry[
                Question
            ]

            model_admin.save_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
                Mock(
                    changed_data=[
                        'text',
                        'points',
                    ],
                ),
                True,
            )

        self.publish_while_admin_waits(
            contest=contest,
            operation=operation,
        )

        question.refresh_from_db()

        self.assertEqual(
            question.text,
            original_text,
        )

        self.assertEqual(
            question.points,
            original_points,
        )

    # =====================================================
    # PUBLICATION VS PRIZE CREATION
    # =====================================================

    def test_publication_blocks_prize_creation(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        operator = create_admin()

        original_count = contest.prizes.count()

        def operation():
            prize = Prize(
                contest_id=contest.pk,
                name='Unauthorized prize',
                description='Concurrent creation',
                quantity=1,
                display_order=99,
            )

            model_admin = admin.site._registry[
                Prize
            ]

            model_admin.save_model(
                self.admin_request(
                    operator.pk,
                ),
                prize,
                Mock(),
                False,
            )

        self.publish_while_admin_waits(
            contest=contest,
            operation=operation,
        )

        self.assertEqual(
            contest.prizes.count(),
            original_count,
        )

        self.assertFalse(
            contest.prizes.filter(
                name='Unauthorized prize',
            ).exists()
        )

    # =====================================================
    # PUBLICATION VS QUESTION DELETION
    # =====================================================

    def test_publication_blocks_question_deletion(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        question = quiz['questions'][0]

        operator = create_admin()

        original_count = contest.questions.count()
        original_choices = question.choices.count()

        def operation():
            obj = Question.objects.get(
                pk=question.pk,
            )

            model_admin = admin.site._registry[
                Question
            ]

            model_admin.delete_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
            )

        self.publish_while_admin_waits(
            contest=contest,
            operation=operation,
        )

        self.assertEqual(
            contest.questions.count(),
            original_count,
        )

        question.refresh_from_db()

        self.assertEqual(
            question.choices.count(),
            original_choices,
        )

    # =====================================================
    # MISSING CONTEST
    # =====================================================

    def test_publish_missing_contest(self):
        with self.assertRaises(
            ValidationError,
        ) as context:

            publish_contest(
                contest_id=999999999,
            )

        self.assertEqual(
            context.exception.code,
            'contest_not_found',
        )

    # =====================================================
    # ADMIN MUTATION BEFORE PUBLICATION
    # =====================================================

    def admin_mutation_while_publication_waits(
        self,
        contest,
        operation,
        expected_error,
    ):
        worker_pids = Queue(maxsize=1)

        def worker():
            close_old_connections()

            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SET lock_timeout = '15s'"
                    )

                    cursor.execute(
                        "SET statement_timeout = '20s'"
                    )

                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    worker_pids.put(
                        cursor.fetchone()[0]
                    )

                try:
                    publish_contest(
                        contest_id=contest.pk,
                    )

                    return ('ok', [])

                except ValidationError as exc:
                    return (
                        'validation_error',
                        exc.messages,
                    )

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=1,
        ) as executor:

            with transaction.atomic():

                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    blocker_pid = cursor.fetchone()[0]

                # Execute the administrative mutation
                # while keeping its transaction open.

                operation()

                future = executor.submit(worker)

                worker_pid = worker_pids.get(
                    timeout=10,
                )

                self.wait_until_blocked(
                    worker_pid=worker_pid,
                    blocker_pid=blocker_pid,
                )

                self.assertFalse(
                    future.done()
                )

            # Administrative mutation committed.
            # Publication must validate the new state.

            status, errors = future.result(
                timeout=30,
            )

        self.assertEqual(
            status,
            'validation_error',
        )

        self.assertTrue(
            any(
                expected_error in error
                for error in errors
            ),
            errors,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.DRAFT,
        )

    # =====================================================
    # PUBLICATION BEFORE SPONSOR DEACTIVATION
    # =====================================================

    def test_publication_blocks_sponsor_deactivation(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        sponsor = contest.sponsors.get()

        operator = create_admin()

        def operation():
            obj = Sponsor.objects.get(
                pk=sponsor.pk,
            )

            obj.is_active = False

            model_admin = admin.site._registry[
                Sponsor
            ]

            model_admin.save_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
                Mock(
                    changed_data=['is_active'],
                ),
                True,
            )

        self.publish_while_admin_waits(
            contest=contest,
            operation=operation,
        )

        sponsor.refresh_from_db()

        self.assertTrue(
            sponsor.is_active
        )

    # =====================================================
    # SPONSOR DEACTIVATION BEFORE PUBLICATION
    # =====================================================

    def test_sponsor_deactivation_blocks_publication(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        sponsor = contest.sponsors.get()

        operator = create_admin()

        def operation():
            obj = Sponsor.objects.get(
                pk=sponsor.pk,
            )

            obj.is_active = False

            model_admin = admin.site._registry[
                Sponsor
            ]

            model_admin.save_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
                Mock(
                    changed_data=['is_active'],
                ),
                True,
            )

        self.admin_mutation_while_publication_waits(
            contest=contest,
            operation=operation,
            expected_error=(
                f"Sponsor '{sponsor.name}' is inactive."
            ),
        )

        sponsor.refresh_from_db()

        self.assertFalse(
            sponsor.is_active
        )

    # =====================================================
    # LAST QUESTION DELETION BEFORE PUBLICATION
    # =====================================================

    def test_last_question_deletion_blocks_publication(self):
        quiz = self.create_publishable_contest(
            question_count=1,
        )

        contest = quiz['contest']
        question = quiz['questions'][0]

        operator = create_admin()

        question_id = question.pk

        self.assertEqual(
            contest.questions.count(),
            1,
        )

        def operation():
            obj = Question.objects.get(
                pk=question_id,
            )

            model_admin = admin.site._registry[
                Question
            ]

            model_admin.delete_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
            )

        self.admin_mutation_while_publication_waits(
            contest=contest,
            operation=operation,
            expected_error=(
                'At least one question is required.'
            ),
        )

        self.assertFalse(
            Question.objects.filter(
                pk=question_id,
            ).exists()
        )

        self.assertEqual(
            contest.questions.count(),
            0,
        )

    # =====================================================
    # LAST PRIZE DELETION BEFORE PUBLICATION
    # =====================================================

    def test_last_prize_deletion_blocks_publication(self):
        quiz = self.create_publishable_contest()

        contest = quiz['contest']
        prize = quiz['prize']

        operator = create_admin()

        prize_id = prize.pk

        self.assertEqual(
            contest.prizes.count(),
            1,
        )

        def operation():
            obj = Prize.objects.get(
                pk=prize_id,
            )

            model_admin = admin.site._registry[
                Prize
            ]

            model_admin.delete_model(
                self.admin_request(
                    operator.pk,
                ),
                obj,
            )

        self.admin_mutation_while_publication_waits(
            contest=contest,
            operation=operation,
            expected_error=(
                'At least one prize is required.'
            ),
        )

        self.assertFalse(
            Prize.objects.filter(
                pk=prize_id,
            ).exists()
        )

        self.assertEqual(
            contest.prizes.count(),
            0,
        )

# =========================================================
# CONTEST CANCELLATION CONCURRENCY
# =========================================================

@skipUnless(
    connection.vendor == 'postgresql',
    'PostgreSQL locking required',
)
@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class ContestCancellationConcurrencyTests(TransactionTestCase):

    race = ContestConcurrencyTests.race
    operator = ContestConcurrencyTests.operator
    wait_until_blocked = (
        ContestConcurrencyTests.wait_until_blocked
    )

    # =====================================================
    # HELPERS
    # =====================================================

    def cancel(self, contest_id, operator_id, reason=None):
        return cancel_contest(
            contest_id=contest_id,
            operator=self.operator(operator_id),
            reason=reason or 'Concurrent cancellation',
        )

    def cancellation_job(self, contest):
        return Job.objects.get(
            contest=contest,
            job_type=Job.JobType.CANCELLATION,
        )

    def notifications(self, contest, notification_type):
        return Notification.objects.filter(
            notification_type=notification_type,
            deduplication_key__startswith=(
                f'contest:{contest.pk}:'
            ),
        )

    def answers(self, quiz):
        return {
            question.pk: choice.pk
            for question, choice in zip(
                quiz['questions'],
                quiz['correct_choices'],
            )
        }

    def run_ordered_operations(
        self,
        first_operation,
        second_operation,
    ):
        """
        Execute the first operation inside an open transaction.

        Verify that the second operation actually waits for
        the PostgreSQL transaction lock before committing
        the first operation.
        """

        worker_pids = Queue(maxsize=1)

        def worker():
            close_old_connections()

            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SET lock_timeout = '15s'"
                    )

                    cursor.execute(
                        "SET statement_timeout = '20s'"
                    )

                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    worker_pids.put(
                        cursor.fetchone()[0]
                    )

                try:
                    result = second_operation()

                    return ('ok', result.pk)

                except ValidationError as exc:
                    return (
                        'error',
                        getattr(exc, 'code', None),
                    )

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=1,
        ) as executor:

            with transaction.atomic():

                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_backend_pid()"
                    )

                    blocker_pid = cursor.fetchone()[0]

                first_result = first_operation()

                future = executor.submit(worker)

                worker_pid = worker_pids.get(
                    timeout=10,
                )

                self.wait_until_blocked(
                    worker_pid=worker_pid,
                    blocker_pid=blocker_pid,
                )

                self.assertFalse(future.done())

            # The first transaction has committed.
            # The second operation must now validate
            # the latest database state.

            second_result = future.result(
                timeout=30,
            )

        return first_result, second_result

    # =====================================================
    # DUPLICATE CANCELLATION
    # =====================================================

    def test_duplicate_cancellation(self):
        quiz = create_quiz()
        contest = quiz['contest']

        operator = create_admin()

        results = self.race(
            lambda: self.cancel(
                contest.pk,
                operator.pk,
            )
        )

        self.assertEqual(
            results,
            [('ok', contest.pk)] * 2,
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertEqual(
            contest.canceled_by_id,
            operator.pk,
        )

        self.assertIsNotNone(
            contest.canceled_at,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CANCELLATION,
            ).count(),
            1,
        )

    # =====================================================
    # TWO DIFFERENT ADMINISTRATORS
    # =====================================================

    def test_first_cancellation_preserves_audit(self):
        contest = create_quiz()['contest']

        first_operator = create_admin()
        second_operator = create_admin()

        first, second = self.run_ordered_operations(
            first_operation=lambda: self.cancel(
                contest.pk,
                first_operator.pk,
                'First administrative reason',
            ),
            second_operation=lambda: self.cancel(
                contest.pk,
                second_operator.pk,
                'Second administrative reason',
            ),
        )

        self.assertEqual(
            second,
            ('ok', contest.pk),
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.canceled_by_id,
            first_operator.pk,
        )

        self.assertEqual(
            contest.cancellation_reason,
            'First administrative reason',
        )

        self.assertEqual(
            contest.canceled_at,
            first.canceled_at,
        )

        self.assertEqual(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CANCELLATION,
            ).count(),
            1,
        )

    # =====================================================
    # CANCELLATION BEFORE PARTICIPATION
    # =====================================================

    def test_cancellation_blocks_participation(self):
        quiz = create_quiz()

        contest = quiz['contest']
        operator = create_admin()
        user = create_user()

        answers = self.answers(quiz)

        _, result = self.run_ordered_operations(
            first_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
            second_operation=lambda: (
                submit_quiz_participation(
                    contest_id=contest.pk,
                    user=self.operator(user.pk),
                    answers=answers,
                    accepted_rules=True,
                )
            ),
        )

        self.assertEqual(result[0], 'error')

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertFalse(
            Participation.objects.filter(
                contest=contest,
                user=user,
            ).exists()
        )

        self.assertFalse(
            self.notifications(
                contest,
                'contest_participation',
            ).exists()
        )

        job = self.cancellation_job(contest)

        process_notification_job(
            job_id=job.pk,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(job.processed_count, 0)

    # =====================================================
    # PARTICIPATION BEFORE CANCELLATION
    # =====================================================

    def test_existing_participation_survives_cancellation(self):
        quiz = create_quiz()

        contest = quiz['contest']
        operator = create_admin()
        user = create_user()

        answers = self.answers(quiz)

        participation, result = (
            self.run_ordered_operations(
                first_operation=lambda: (
                    submit_quiz_participation(
                        contest_id=contest.pk,
                        user=self.operator(user.pk),
                        answers=answers,
                        accepted_rules=True,
                    )
                ),
                second_operation=lambda: self.cancel(
                    contest.pk,
                    operator.pk,
                ),
            )
        )

        self.assertEqual(
            result,
            ('ok', contest.pk),
        )

        original_score = participation.score
        original_eligibility = participation.is_eligible

        contest.refresh_from_db()
        participation.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertEqual(
            participation.score,
            original_score,
        )

        self.assertEqual(
            participation.is_eligible,
            original_eligibility,
        )

        self.assertEqual(
            Participation.objects.filter(
                contest=contest,
                user=user,
            ).count(),
            1,
        )

        job = self.cancellation_job(contest)

        process_notification_job(
            job_id=job.pk,
        )

        self.assertEqual(
            self.notifications(
                contest,
                'contest_participation',
            ).count(),
            1,
        )

        self.assertEqual(
            self.notifications(
                contest,
                'contest_canceled',
            ).count(),
            1,
        )

    # =====================================================
    # CANCELLATION BEFORE CLOSURE
    # =====================================================

    def test_cancellation_blocks_closure(self):
        contest = create_expired_contest()
        operator = create_admin()

        _, result = self.run_ordered_operations(
            first_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
            second_operation=lambda: close_contest(
                contest_id=contest.pk,
            ),
        )

        self.assertEqual(
            result,
            ('error', 'invalid_contest_status'),
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertFalse(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CLOSURE,
            ).exists()
        )

        self.assertEqual(
            self.cancellation_job(contest).status,
            Job.Status.PENDING,
        )

    # =====================================================
    # CLOSURE BEFORE CANCELLATION
    # =====================================================

    def test_cancellation_after_concurrent_closure(self):
        contest = create_expired_contest()
        operator = create_admin()

        _, result = self.run_ordered_operations(
            first_operation=lambda: close_contest(
                contest_id=contest.pk,
            ),
            second_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
        )

        self.assertEqual(
            result,
            ('ok', contest.pk),
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        closure_job = Job.objects.get(
            contest=contest,
            job_type=Job.JobType.CLOSURE,
        )

        self.assertEqual(
            closure_job.status,
            Job.Status.CANCELED,
        )

        self.assertEqual(
            closure_job.attempts,
            0,
        )

        self.assertEqual(
            self.cancellation_job(contest).status,
            Job.Status.PENDING,
        )

    # =====================================================
    # CANCELLATION BEFORE DRAW
    # =====================================================

    def test_cancellation_blocks_draw(self):
        contest = create_closed_contest()
        operator = create_admin()

        create_prize(contest=contest)

        create_eligible_participation(
            contest=contest,
        )

        _, result = self.run_ordered_operations(
            first_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
            second_operation=lambda: (
                perform_contest_draw(
                    contest_id=contest.pk,
                    performed_by=self.operator(
                        operator.pk,
                    ),
                )
            ),
        )

        self.assertEqual(
            result,
            ('error', 'invalid_contest_status'),
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertFalse(
            ContestDraw.objects.filter(
                contest=contest,
            ).exists()
        )

        self.assertFalse(
            Winner.objects.filter(
                draw__contest=contest,
            ).exists()
        )

    # =====================================================
    # DRAW BEFORE CANCELLATION
    # =====================================================

    def test_completed_draw_blocks_cancellation(self):
        contest = create_closed_contest()
        operator = create_admin()

        create_prize(contest=contest)

        create_eligible_participation(
            contest=contest,
        )

        _, result = self.run_ordered_operations(
            first_operation=lambda: (
                perform_contest_draw(
                    contest_id=contest.pk,
                    performed_by=self.operator(
                        operator.pk,
                    ),
                )
            ),
            second_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
        )

        self.assertEqual(
            result,
            ('error', 'invalid_contest_status'),
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertEqual(
            ContestDraw.objects.filter(
                contest=contest,
            ).count(),
            1,
        )

        self.assertEqual(
            Winner.objects.filter(
                draw__contest=contest,
            ).count(),
            1,
        )

        self.assertIsNone(contest.canceled_at)
        self.assertIsNone(contest.canceled_by_id)

        self.assertFalse(
            Job.objects.filter(
                contest=contest,
                job_type=Job.JobType.CANCELLATION,
            ).exists()
        )

    # =====================================================
    # CANCELLATION BEFORE CLOSURE JOB PROCESSING
    # =====================================================

    def test_cancellation_stops_waiting_closure_job(self):
        contest = create_closed_contest()
        operator = create_admin()

        create_eligible_participation(
            contest=contest,
        )

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=Job.JobType.CLOSURE,
        )

        _, result = self.run_ordered_operations(
            first_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
            second_operation=lambda: (
                process_notification_job(
                    job_id=job.pk,
                )
            ),
        )

        self.assertEqual(
            result,
            ('ok', job.pk),
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.CANCELED,
        )

        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.processed_count, 0)

        self.assertFalse(
            self.notifications(
                contest,
                'contest_closed',
            ).exists()
        )

    # =====================================================
    # PARTIAL CLOSURE JOB BEFORE CANCELLATION
    # =====================================================

    def test_cancellation_preserves_processed_job_progress(self):
        contest = create_closed_contest()
        operator = create_admin()

        for _ in range(3):
            create_eligible_participation(
                contest=contest,
            )

        job = create_notification_job(
            contest_id=contest.pk,
            job_type=Job.JobType.CLOSURE,
        )

        first, result = self.run_ordered_operations(
            first_operation=lambda: (
                process_notification_job(
                    job_id=job.pk,
                    batch_size=2,
                )
            ),
            second_operation=lambda: self.cancel(
                contest.pk,
                operator.pk,
            ),
        )

        self.assertEqual(
            result,
            ('ok', contest.pk),
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.CANCELED,
        )

        self.assertEqual(job.attempts, 1)
        self.assertEqual(job.processed_count, 2)
        self.assertEqual(job.created_count, 2)

        self.assertEqual(
            job.last_participation_id,
            first.last_participation_id,
        )

        process_notification_job(
            job_id=job.pk,
        )

        job.refresh_from_db()

        self.assertEqual(job.attempts, 1)
        self.assertEqual(job.processed_count, 2)

        self.assertEqual(
            self.notifications(
                contest,
                'contest_closed',
            ).count(),
            2,
        )

        cancellation_job = self.cancellation_job(
            contest,
        )

        process_notification_job(
            job_id=cancellation_job.pk,
        )

        cancellation_job.refresh_from_db()

        self.assertEqual(
            cancellation_job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(
            cancellation_job.processed_count,
            3,
        )

        self.assertEqual(
            self.notifications(
                contest,
                'contest_canceled',
            ).count(),
            3,
        )

    # =====================================================
    # CONCURRENT CANCELLATION JOB PROCESSING
    # =====================================================

    def test_concurrent_cancellation_job_processing(self):
        contest = create_quiz()['contest']
        operator = create_admin()

        for _ in range(3):
            create_eligible_participation(
                contest=contest,
            )

        self.cancel(
            contest.pk,
            operator.pk,
        )

        job = self.cancellation_job(contest)

        results = self.race(
            lambda: process_notification_job(
                job_id=job.pk,
                batch_size=2,
            )
        )

        self.assertEqual(
            results,
            [('ok', job.pk)] * 2,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(job.attempts, 2)
        self.assertEqual(job.processed_count, 3)
        self.assertEqual(job.created_count, 3)
        self.assertEqual(job.existing_count, 0)
        self.assertEqual(job.skipped_count, 0)

        notifications = self.notifications(
            contest,
            'contest_canceled',
        )

        self.assertEqual(
            notifications.count(),
            3,
        )

        self.assertEqual(
            notifications.values(
                'user_id',
            ).distinct().count(),
            3,
        )

    # =====================================================
    # CONCURRENT PROCESSING OF SINGLE BATCH
    # =====================================================

    def test_completed_cancellation_job_is_not_reprocessed(self):
        contest = create_quiz()['contest']
        operator = create_admin()

        create_eligible_participation(
            contest=contest,
        )

        self.cancel(
            contest.pk,
            operator.pk,
        )

        job = self.cancellation_job(contest)

        results = self.race(
            lambda: process_notification_job(
                job_id=job.pk,
                batch_size=10,
            )
        )

        self.assertEqual(
            results,
            [('ok', job.pk)] * 2,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(job.attempts, 1)
        self.assertEqual(job.processed_count, 1)
        self.assertEqual(job.created_count, 1)

        self.assertEqual(
            self.notifications(
                contest,
                'contest_canceled',
            ).count(),
            1,
        )
