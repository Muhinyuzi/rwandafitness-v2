from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from rest_framework.authtoken.models import Token
from rest_framework.test import APITransactionTestCase

from contests.models import (
    Contest,
    ContestDraw,
    ContestNotificationJob,
    Participation,
    PrizeTranslation,
    QuestionTranslation,
    ChoiceTranslation,
    Winner,
)

from contests.services.cancellation import cancel_contest
from contests.services.notifications import notify_contest_canceled
from contests.services.publication import publish_contest
from contests.services.closure import close_contest
from contests.services.draw import perform_contest_draw
from contests.services.replacement import perform_replacement_draw
from contests.services.results import finalize_contest_results
from contests.services.notification_jobs import process_notification_job
from contests.services.closure import notify_contest_closed
from contests.services.statistics import get_contest_statistics

from contests.services.winners import (
    mark_winner_contacted,
    confirm_winner,
    publish_winner,
    disqualify_winner,
    mark_winner_delivered,
)

from contests.tasks import reconcile_collective_notifications

from notifications.models import Notification

from .factories import (
    create_admin,
    create_user,
    create_quiz,
    create_contest_translation,
    create_contest_sponsor,
)


Job = ContestNotificationJob


@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "contest-end-to-end-tests",
        },
    },
)
class ContestEndToEndTests(APITransactionTestCase):

    # =====================================================
    # SETUP
    # =====================================================

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        self.admin = create_admin()

        self.users = [
            create_user(),
            create_user(),
            create_user(),
        ]

        self.quiz = create_quiz(
            status=Contest.Status.DRAFT,
            question_count=5,
            points_per_question=1,
            prize_quantity=1,
            minimum_score_percentage=100,
        )

        self.contest = self.quiz["contest"]
        self.prize = self.quiz["prize"]

        self.sponsorship = create_contest_sponsor(
            contest=self.contest,
        )

        self.sponsor = self.sponsorship.sponsor

        self.prize.sponsor = self.sponsor
        self.prize.save(update_fields=["sponsor"])

        self.create_translations()

        self.participations = []

    # =====================================================
    # TRANSLATIONS
    # =====================================================

    def create_translations(self):

        create_contest_translation(
            contest=self.contest,
            language="rw",
            title="Irushanwa rya fitness",
        )

        for language in ("en", "rw"):

            PrizeTranslation.objects.create(
                prize=self.prize,
                language=language,
                name=self.prize.name,
                description=self.prize.description,
            )

            for question in self.quiz["questions"]:

                QuestionTranslation.objects.create(
                    question=question,
                    language=language,
                    text=question.text,
                    explanation=question.explanation,
                )

                for choice in question.choices.all():

                    ChoiceTranslation.objects.create(
                        choice=choice,
                        language=language,
                        text=choice.text,
                    )

    # =====================================================
    # API HELPERS
    # =====================================================

    def url(self, name):

        return reverse(
            f"contests:{name}",
            kwargs={"slug": self.contest.slug},
        )

    def authenticate(self, user):

        token, _ = Token.objects.get_or_create(
            user=user,
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )

    def anonymous(self):

        self.client.credentials()

    def personal(self, user):

        self.authenticate(user)

        response = self.client.get(
            self.url("my-participation-status"),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertTrue(
            response.data["has_participated"],
        )

        return response.data["participation"]

    def public_winners(self):

        self.anonymous()

        response = self.client.get(
            self.url("contest-winners"),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        return response.data["winners"]

    def record_event(self, event_type, **extra):

        response = self.client.post(
            self.url("contest-events"),
            {
                "event_type": event_type,
                **extra,
            },
            format="json",
        )

        self.assertIn(
            response.status_code,
            (200, 201),
            response.data,
        )

    # =====================================================
    # NOTIFICATION HELPERS
    # =====================================================

    def assert_notification(self, *, user, key):

        notifications = Notification.objects.filter(
            deduplication_key=key,
        )

        self.assertEqual(
            notifications.count(),
            1,
            key,
        )

        notification = notifications.get()

        self.assertEqual(
            notification.user_id,
            user.pk,
        )

        return notification

    def participation_key(self, participation):

        return (
            f"contest:{self.contest.pk}:"
            f"participation:{participation.pk}"
        )

    def closure_key(self, user):

        return (
            f"contest:{self.contest.pk}:"
            f"closed:user:{user.pk}"
        )

    def results_key(self, user):

        return (
            f"contest:{self.contest.pk}:"
            f"results:user:{user.pk}"
        )

    def winner_key(self, winner, suffix):

        return (
            f"contest:{self.contest.pk}:"
            f"winner:{winner.pk}:{suffix}"
        )

    def assert_collective_notifications(self, job_type):

        key_builder = {
            Job.JobType.CLOSURE: self.closure_key,
            Job.JobType.RESULTS: self.results_key,
            Job.JobType.CANCELLATION: self.cancellation_key,
        }[job_type]

        for user in self.users:

            self.assert_notification(
                user=user,
                key=key_builder(user),
            )

    # =====================================================
    # PUBLISH CONTEST
    # =====================================================

    def publish(self):

        self.anonymous()

        response = self.client.get(
            self.url("contest-detail"),
        )

        self.assertEqual(
            response.status_code,
            404,
        )

        self.contest = publish_contest(
            self.contest.pk,
        )

        self.assertEqual(
            self.contest.status,
            Contest.Status.PUBLISHED,
        )

        response = self.client.get(
            self.url("contest-detail"),
            {"lang": "en"},
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            len(response.data["questions"]),
            5,
        )

        for question in response.data["questions"]:

            self.assertNotIn(
                "explanation",
                question,
            )

            for choice in question["choices"]:

                self.assertNotIn(
                    "is_correct",
                    choice,
                )

        response = self.client.get(
            self.url("contest-detail"),
            {"lang": "rw"},
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["title"],
            "Irushanwa rya fitness",
        )

    # =====================================================
    # REAL API PARTICIPATION
    # =====================================================

    def submit_participation(
        self,
        *,
        user,
        correct_count,
    ):

        self.authenticate(user)

        self.record_event("view")
        self.record_event("start")

        answers = []

        for index, question in enumerate(
            self.quiz["questions"],
        ):

            choices = (
                self.quiz["correct_choices"]
                if index < correct_count
                else self.quiz["incorrect_choices"]
            )

            answers.append({
                "question_id": question.pk,
                "choice_id": choices[index].pk,
            })

        response = self.client.post(
            self.url("contest-submit"),
            {
                "accepted_rules": True,
                "answers": answers,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        participation = Participation.objects.get(
            contest=self.contest,
            user=user,
        )

        self.assertEqual(
            participation.score,
            correct_count,
        )

        self.assertEqual(
            participation.maximum_score,
            5,
        )

        self.assertEqual(
            participation.is_eligible,
            correct_count == 5,
        )

        personal = self.personal(user)

        self.assertFalse(
            personal["results_available"],
        )

        self.assertIsNone(personal["score"])
        self.assertIsNone(personal["is_eligible"])
        self.assertIsNone(personal["has_won"])

        self.assert_notification(
            user=user,
            key=self.participation_key(
                participation,
            ),
        )

        self.participations.append(
            participation,
        )

        return participation

    def publish_and_participate(self):

        self.publish()

        for user, score in zip(
            self.users,
            (5, 5, 2),
        ):

            self.submit_participation(
                user=user,
                correct_count=score,
            )

        self.assertEqual(
            Participation.objects.filter(
                contest=self.contest,
            ).count(),
            3,
        )

        self.assertEqual(
            Participation.objects.filter(
                contest=self.contest,
                is_eligible=True,
            ).count(),
            2,
        )

    # =====================================================
    # NOTIFICATION JOB PROCESSING
    # =====================================================

    def get_job(self, job_type):

        return Job.objects.get(
            contest=self.contest,
            job_type=job_type,
        )

    def complete_job(self, job_type):

        job = self.get_job(job_type)

        # Batch size 2 forces multiple batches
        # for the three participants.

        for _ in range(5):

            job = process_notification_job(
                job_id=job.pk,
                batch_size=2,
            )

            if job.status == Job.Status.COMPLETED:
                break

            self.assertEqual(
                job.status,
                Job.Status.PENDING,
            )

        self.assertEqual(
            job.status,
            Job.Status.COMPLETED,
        )

        self.assertEqual(
            job.processed_count,
            3,
        )

        self.assertEqual(
            job.created_count + job.existing_count,
            3,
        )

        self.assertEqual(
            job.skipped_count,
            0,
        )

        self.assertIsNotNone(
            job.completed_at,
        )

        self.assert_collective_notifications(
            job_type,
        )

        # Reprocessing a completed job must
        # not change its counters.

        snapshot = Job.objects.filter(
            pk=job.pk,
        ).values().get()

        process_notification_job(
            job_id=job.pk,
            batch_size=2,
        )

        self.assertEqual(
            Job.objects.filter(
                pk=job.pk,
            ).values().get(),
            snapshot,
        )

        return job

    # =====================================================
    # CLOSE CONTEST
    # =====================================================

    def close(self):

        self.contest = close_contest(
            contest_id=self.contest.pk,
        )

        self.assertEqual(
            self.contest.status,
            Contest.Status.CLOSED,
        )

        job = self.get_job(
            Job.JobType.CLOSURE,
        )

        self.assertEqual(
            job.status,
            Job.Status.PENDING,
        )

        for participation in self.participations:

            personal = self.personal(
                participation.user,
            )

            self.assertTrue(
                personal["results_available"],
            )

            self.assertEqual(
                personal["score"],
                participation.score,
            )

            self.assertEqual(
                personal["is_eligible"],
                participation.is_eligible,
            )

    # =====================================================
    # REAL RANDOM DRAW
    # =====================================================

    def draw(self):

        draw = perform_contest_draw(
            contest_id=self.contest.pk,
            performed_by=self.admin,
            notes="End-to-end contest draw",
        )

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertEqual(
            draw.eligible_participants_count,
            2,
        )

        self.assertEqual(
            draw.winners_count,
            1,
        )

        self.assertEqual(
            ContestDraw.objects.filter(
                contest=self.contest,
            ).count(),
            1,
        )

        winner = Winner.objects.get(
            draw=draw,
        )

        eligible_ids = {
            participation.pk
            for participation in self.participations
            if participation.is_eligible
        }

        self.assertIn(
            winner.participation_id,
            eligible_ids,
        )

        self.assertEqual(
            winner.prize_id,
            self.prize.pk,
        )

        self.assertEqual(
            winner.status,
            Winner.Status.SELECTED,
        )

        self.assertFalse(
            winner.is_published,
        )

        self.assertEqual(
            set(draw.audit_data["eligible_participation_ids"]),
            eligible_ids,
        )

        self.assertEqual(
            draw.audit_data["selected_participation_ids"],
            [winner.participation_id],
        )

        self.assertEqual(
            self.public_winners(),
            [],
        )

        return winner

    # =====================================================
    # CONFIRM AND PUBLISH WINNER
    # =====================================================

    def confirm_and_publish(self, winner):

        winner = mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
        )

        self.assertEqual(
            winner.status,
            Winner.Status.CONTACTED,
        )

        winner = confirm_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        self.assertEqual(
            winner.status,
            Winner.Status.CONFIRMED,
        )

        self.assertEqual(
            self.public_winners(),
            [],
        )

        winner = publish_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        self.assertTrue(
            winner.is_published,
        )

        self.assertIsNotNone(
            winner.published_at,
        )

        self.assertEqual(
            len(self.public_winners()),
            1,
        )

        user = winner.participation.user

        self.assertTrue(
            self.personal(user)["has_won"],
        )

        notification = self.assert_notification(
            user=user,
            key=self.winner_key(
                winner,
                "published",
            ),
        )

        publish_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        repeated = self.assert_notification(
            user=user,
            key=self.winner_key(
                winner,
                "published",
            ),
        )

        self.assertEqual(
            repeated.pk,
            notification.pk,
        )

        return winner

    # =====================================================
    # FINALIZE RESULTS
    # =====================================================

    def finalize(self, winner):

        self.contest = finalize_contest_results(
            contest_id=self.contest.pk,
            operator=self.admin,
        )

        self.assertIsNotNone(
            self.contest.results_finalized_at,
        )

        draw = ContestDraw.objects.get(
            contest=self.contest,
        )

        self.assertIn(
            "results_finalization",
            draw.audit_data,
        )

        self.complete_job(
            Job.JobType.RESULTS,
        )

        for participation in self.participations:

            personal = self.personal(
                participation.user,
            )

            self.assertTrue(
                personal["results_are_finalized"],
            )

            self.assertEqual(
                personal["has_won"],
                participation.pk
                == winner.participation_id,
            )

        with self.assertRaises(ValidationError) as error:

            disqualify_winner(
                winner_id=winner.pk,
                operator=self.admin,
                reason="Attempt after finalization",
            )

        self.assertEqual(
            error.exception.code,
            "results_already_finalized",
        )

    # =====================================================
    # DELIVER PRIZE
    # =====================================================

    def deliver(self, winner):

        winner = mark_winner_delivered(
            winner_id=winner.pk,
            operator=self.admin,
        )

        self.assertEqual(
            winner.status,
            Winner.Status.DELIVERED,
        )

        self.assertIsNotNone(
            winner.delivered_at,
        )

        self.assertTrue(
            winner.is_published,
        )

        self.assertTrue(
            self.public_winners()[0]["is_delivered"],
        )

        user = winner.participation.user

        notification = self.assert_notification(
            user=user,
            key=self.winner_key(
                winner,
                "delivered",
            ),
        )

        mark_winner_delivered(
            winner_id=winner.pk,
            operator=self.admin,
        )

        repeated = self.assert_notification(
            user=user,
            key=self.winner_key(
                winner,
                "delivered",
            ),
        )

        self.assertEqual(
            repeated.pk,
            notification.pk,
        )

        return winner

    # =====================================================
    # FINAL STATISTICS
    # =====================================================

    def assert_final_statistics(
        self,
        *,
        disqualified_count=0,
    ):

        statistics = get_contest_statistics(
            contest_id=self.contest.pk,
        )

        marketing = statistics["marketing"]
        participation = statistics["participation"]
        prizes = statistics["prizes"]
        conversion = statistics["conversion"]

        self.assertEqual(
            marketing["unique_viewers"],
            3,
        )

        self.assertEqual(
            marketing["unique_starters"],
            3,
        )

        self.assertEqual(
            marketing["submission_events"],
            3,
        )

        expected_participation = {
            "total_participants": 3,
            "eligible_participants": 2,
            "ineligible_participants": 1,
            "average_score": Decimal("4.00"),
            "average_score_percentage": Decimal("80.00"),
            "eligibility_rate": Decimal("66.67"),
            "perfect_scores": 2,
        }

        for field, expected in expected_participation.items():

            self.assertEqual(
                participation[field],
                expected,
                field,
            )

        expected_prizes = {
            "total_prizes": 1,
            "active_winners": 1,
            "delivered_prizes": 1,
            "unassigned_prizes": 0,
            "overallocated_prizes": 0,
            "pending_delivery": 0,
            "delivery_rate": Decimal("100.00"),
            "total_estimated_value": Decimal("30000.00"),
            "disqualified_winners": disqualified_count,
            "total_winner_records": 1 + disqualified_count,
            "currency": "RWF",
        }

        for field, expected in expected_prizes.items():

            self.assertEqual(
                prizes[field],
                expected,
                field,
            )

        self.assertEqual(
            conversion["participants_to_starts_ratio"],
            Decimal("100.00"),
        )

        self.assertEqual(
            len(statistics["sponsors"]),
            1,
        )

        sponsor = statistics["sponsors"][0]

        self.assertEqual(
            sponsor["sponsor_id"],
            self.sponsor.pk,
        )

        self.assertEqual(
            sponsor["total_prizes"],
            1,
        )

        self.assertEqual(
            sponsor["delivered_prizes"],
            1,
        )

        self.assertEqual(
            sponsor["total_estimated_value"],
            Decimal("30000.00"),
        )

    # =====================================================
    # TEST 1: COMPLETE NOMINAL LIFECYCLE
    # =====================================================

    def test_complete_contest_lifecycle(self):

        self.publish_and_participate()

        future = (
            self.contest.draw_at
            + timedelta(minutes=1)
        )

        with patch(
            "django.utils.timezone.now",
            return_value=future,
        ):

            self.close()

            self.complete_job(
                Job.JobType.CLOSURE,
            )

            winner = self.draw()

            winner = self.confirm_and_publish(
                winner,
            )

            self.finalize(winner)

            self.deliver(winner)

            self.assert_final_statistics()

    # =====================================================
    # TEST 2: NOTIFICATION FAILURE AND RECOVERY
    # =====================================================

    def test_notification_failure_and_recovery(self):

        self.publish_and_participate()

        future = (
            self.contest.draw_at
            + timedelta(minutes=1)
        )

        with patch(
            "django.utils.timezone.now",
            return_value=future,
        ) as clock:

            self.close()

            job = self.get_job(
                Job.JobType.CLOSURE,
            )

            failing_participation = (
                self.participations[0]
            )

            def failing_notification(*, participation):

                result = notify_contest_closed(
                    participation=participation,
                )

                if (
                    participation.pk
                    == failing_participation.pk
                ):

                    raise RuntimeError(
                        "Simulated notification failure",
                    )

                return result

            with patch(
                "contests.services.closure.notify_contest_closed",
                side_effect=failing_notification,
            ):

                with self.assertLogs(
                    "contests.services.notification_jobs",
                    level="ERROR",
                ):

                    job = process_notification_job(
                        job_id=job.pk,
                        batch_size=3,
                    )

            self.assertEqual(
                job.status,
                Job.Status.FAILED,
            )

            self.assertEqual(
                job.processed_count,
                0,
            )

            self.assertEqual(
                job.created_count,
                0,
            )

            self.assertEqual(
                job.consecutive_failures,
                1,
            )

            self.assertEqual(
                job.last_error,
                "RuntimeError",
            )

            for user in self.users:

                self.assertFalse(
                    Notification.objects.filter(
                        deduplication_key=self.closure_key(user),
                    ).exists(),
                )

            snapshot = Job.objects.filter(
                pk=job.pk,
            ).values().get()

            # Reconciliation recovers missing
            # notifications without modifying
            # the failed job's accounting.

            reconcile_collective_notifications()

            self.assert_collective_notifications(
                Job.JobType.CLOSURE,
            )

            self.assertEqual(
                Job.objects.filter(
                    pk=job.pk,
                ).values().get(),
                snapshot,
            )

            notification_ids = {
                user.pk: Notification.objects.get(
                    deduplication_key=self.closure_key(user),
                ).pk
                for user in self.users
            }

            # Advance the clock beyond retry delay.

            clock.return_value = (
                job.next_attempt_at
                + timedelta(seconds=1)
            )

            job = self.complete_job(
                Job.JobType.CLOSURE,
            )

            self.assertEqual(
                job.created_count,
                0,
            )

            self.assertEqual(
                job.existing_count,
                3,
            )

            self.assertEqual(
                job.consecutive_failures,
                0,
            )

            self.assertEqual(
                job.last_error,
                "",
            )

            for user in self.users:

                notification = self.assert_notification(
                    user=user,
                    key=self.closure_key(user),
                )

                self.assertEqual(
                    notification.pk,
                    notification_ids[user.pk],
                )

            winner = self.draw()

            winner = self.confirm_and_publish(
                winner,
            )

            self.finalize(winner)

            self.deliver(winner)

            self.assert_final_statistics()

    # =====================================================
    # TEST 3: DISQUALIFICATION AND REPLACEMENT
    # =====================================================

    def test_disqualification_and_replacement_lifecycle(self):

        self.publish_and_participate()

        future = (
            self.contest.draw_at
            + timedelta(minutes=1)
        )

        with patch(
            "django.utils.timezone.now",
            return_value=future,
        ):

            self.close()

            self.complete_job(
                Job.JobType.CLOSURE,
            )

            original = self.draw()

            original = self.confirm_and_publish(
                original,
            )

            original_user = (
                original.participation.user
            )

            original = disqualify_winner(
                winner_id=original.pk,
                operator=self.admin,
                reason="Winner no longer eligible for prize",
            )

            self.assertEqual(
                original.status,
                Winner.Status.DISQUALIFIED,
            )

            self.assertFalse(
                original.is_published,
            )

            self.assertIsNone(
                original.published_at,
            )

            self.assertEqual(
                self.public_winners(),
                [],
            )

            self.assert_notification(
                user=original_user,
                key=self.winner_key(
                    original,
                    "disqualified",
                ),
            )

            replacement = perform_replacement_draw(
                winner_id=original.pk,
                operator=self.admin,
                reason="Replace disqualified winner",
            )

            self.assertNotEqual(
                replacement.pk,
                original.pk,
            )

            self.assertNotEqual(
                replacement.participation_id,
                original.participation_id,
            )

            self.assertTrue(
                replacement.participation.is_eligible,
            )

            self.assertEqual(
                replacement.prize_id,
                original.prize_id,
            )

            self.assertEqual(
                replacement.draw_id,
                original.draw_id,
            )

            self.assertEqual(
                replacement.status,
                Winner.Status.SELECTED,
            )

            self.assertFalse(
                replacement.is_published,
            )

            with self.assertRaises(ValidationError) as error:

                perform_replacement_draw(
                    winner_id=original.pk,
                    operator=self.admin,
                    reason="Duplicate replacement",
                )

            self.assertEqual(
                error.exception.code,
                "winner_already_replaced",
            )

            draw = ContestDraw.objects.get(
                pk=original.draw_id,
            )

            replacements = draw.audit_data[
                "replacements"
            ]

            self.assertEqual(
                len(replacements),
                1,
            )

            self.assertEqual(
                replacements[0]["replaced_winner_id"],
                original.pk,
            )

            self.assertEqual(
                replacements[0]["replacement_winner_id"],
                replacement.pk,
            )

            self.assertEqual(
                draw.audit_data["selected_participation_ids"],
                [original.participation_id],
            )

            replacement = self.confirm_and_publish(
                replacement,
            )

            self.finalize(replacement)

            self.assertIs(
                self.personal(original_user)["has_won"],
                False,
            )

            with self.assertRaises(ValidationError) as error:

                perform_replacement_draw(
                    winner_id=original.pk,
                    operator=self.admin,
                    reason="Replacement after finalization",
                )

            self.assertEqual(
                error.exception.code,
                "results_already_finalized",
            )

            self.deliver(replacement)

            self.assert_final_statistics(
                disqualified_count=1,
            )
    # =====================================================
    # CANCELLATION LIFECYCLE
    # =====================================================

    def cancellation_key(self, user):
        return f"contest:{self.contest.pk}:canceled:user:{user.pk}"

    def cancel(self):
        self.contest = cancel_contest(
            contest_id=self.contest.pk,
            operator=self.admin,
            reason="Confidential cancellation reason",
        )
        self.assertEqual(self.contest.status, Contest.Status.CANCELED)
        self.assertEqual(self.contest.canceled_by_id, self.admin.pk)
        self.assertIsNotNone(self.contest.canceled_at)
        self.assertEqual(self.contest.cancellation_reason,
                         "Confidential cancellation reason")
        self.assertFalse(self.contest.is_featured)
        return self.get_job(Job.JobType.CANCELLATION)

    def assert_canceled_lifecycle(self):
        self.anonymous()
        for name in ("contest-detail", "contest-winners"):
            response = self.client.get(self.url(name))
            self.assertEqual(response.status_code, 404, response.data)

        for participation in self.participations:
            personal = self.personal(participation.user)
            response = self.client.get(reverse("contests:my-participation-list"))
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["count"], 1)
            for row in (personal, response.data["results"][0]):
                self.assertEqual(row["id"], participation.pk)
                self.assertEqual(row["contest_status"], Contest.Status.CANCELED)
                for field in ("results_available", "draw_completed", "results_are_finalized"):
                    self.assertFalse(row[field], field)
                for field in ("score", "score_percentage", "is_eligible", "has_won",
                              "winner", "results_finalized_at"):
                    self.assertIsNone(row[field], field)
                for field in ("cancellation_reason", "canceled_by", "canceled_by_id", "canceled_at"):
                    self.assertNotIn(field, row)
            notification = self.assert_notification(
                user=participation.user, key=self.cancellation_key(participation.user))
            self.assertEqual(notification.notification_type, "contest_canceled")
            self.assertEqual(notification.link, "/my-participations")
            self.assertNotIn("Confidential cancellation reason", notification.message)
            self.assert_notification(user=participation.user,
                                     key=self.participation_key(participation))
        self.assertFalse(ContestDraw.objects.filter(contest=self.contest).exists())
        self.assertFalse(Winner.objects.filter(draw__contest=self.contest).exists())
        self.assertFalse(self.contest.notification_jobs.filter(job_type=Job.JobType.RESULTS).exists())

    def test_cancellation_before_closure_lifecycle(self):
        self.publish_and_participate()
        original = list(Participation.objects.filter(contest=self.contest).order_by("pk").values())
        self.assertGreater(self.contest.ends_at, timezone.now())
        job = self.cancel()
        self.assertEqual(job.status, Job.Status.PENDING)
        self.assertEqual(job.attempts, 0)
        self.assertFalse(Notification.objects.filter(notification_type="contest_canceled").exists())
        job = self.complete_job(Job.JobType.CANCELLATION)
        self.assertEqual(job.created_count, 3)
        self.assertEqual(job.attempts, 2)
        self.assert_canceled_lifecycle()
        self.assertEqual(list(Participation.objects.filter(contest=self.contest).order_by("pk").values()), original)
        self.assertFalse(self.contest.notification_jobs.filter(job_type=Job.JobType.CLOSURE).exists())
        snapshot = Job.objects.filter(pk=job.pk).values().get()
        metadata = (self.contest.canceled_at, self.contest.canceled_by_id, self.contest.cancellation_reason)
        repeated = cancel_contest(contest_id=self.contest.pk, operator=create_admin(), reason="Different reason")
        self.assertEqual((repeated.canceled_at, repeated.canceled_by_id, repeated.cancellation_reason), metadata)
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), snapshot)
        self.assertEqual(self.contest.notification_jobs.filter(job_type=Job.JobType.CANCELLATION).count(), 1)

    def test_cancellation_after_partial_closure_lifecycle(self):
        self.publish_and_participate()
        with patch("django.utils.timezone.now", return_value=self.contest.draw_at + timedelta(minutes=1)):
            self.close()
            closure = process_notification_job(job_id=self.get_job(Job.JobType.CLOSURE).pk, batch_size=2)
            self.assertEqual(closure.status, Job.Status.PENDING)
            self.assertEqual(closure.processed_count, 2)
            self.cancel()
            closure.refresh_from_db()
            self.assertEqual(closure.status, Job.Status.CANCELED)
            self.assertEqual(closure.processed_count, 2)
            self.assertEqual(closure.attempts, 1)
            self.assertIsNone(closure.completed_at)
            snapshot = Job.objects.filter(pk=closure.pk).values().get()
            process_notification_job(job_id=closure.pk, batch_size=2)
            reconcile_collective_notifications()
            self.assertEqual(Job.objects.filter(pk=closure.pk).values().get(), snapshot)
            self.assertEqual(Notification.objects.filter(notification_type="contest_closed").count(), 2)
            self.complete_job(Job.JobType.CANCELLATION)
            self.assert_canceled_lifecycle()
            with self.assertRaises(ValidationError) as error:
                perform_contest_draw(contest_id=self.contest.pk, performed_by=self.admin, notes="Forbidden draw")
            self.assertEqual(error.exception.code, "invalid_contest_status")

    def test_cancellation_notification_failure_and_recovery_lifecycle(self):
        self.publish_and_participate()
        job = self.cancel()
        def failing_notification(*, participation):
            notify_contest_canceled(participation=participation)
            raise RuntimeError("Simulated cancellation notification failure")

        with patch("contests.services.cancellation.notify_contest_canceled", side_effect=failing_notification):
            with self.assertLogs("contests.services.notification_jobs", level="ERROR"):
                job = process_notification_job(job_id=job.pk, batch_size=2)
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.processed_count, 0)
        self.assertEqual(job.consecutive_failures, 1)
        self.assertFalse(Notification.objects.filter(notification_type="contest_canceled").exists())
        snapshot = Job.objects.filter(pk=job.pk).values().get()
        reconcile_collective_notifications()
        self.assertEqual(Job.objects.filter(pk=job.pk).values().get(), snapshot)
        ids = {user.pk: self.assert_notification(user=user, key=self.cancellation_key(user)).pk for user in self.users}
        with patch("django.utils.timezone.now", return_value=job.next_attempt_at + timedelta(seconds=1)):
            job = self.complete_job(Job.JobType.CANCELLATION)
            self.assertEqual(job.created_count, 0)
            self.assertEqual(job.existing_count, 3)
            self.assertEqual(job.consecutive_failures, 0)
            self.assertEqual(job.last_error, "")
            self.assert_canceled_lifecycle()
            for user in self.users:
                self.assertEqual(self.assert_notification(user=user, key=self.cancellation_key(user)).pk, ids[user.pk])
