from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
    ContestReconciliationCursor,
    Winner,
)

from .factories import (
    create_user,
    create_admin,
    create_sponsor,
    create_contest,
    create_open_contest,
    create_upcoming_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_finalized_contest,
    create_contest_translation,
    create_contest_sponsor,
    create_prize,
    create_question,
    create_choice,
    create_participation,
    create_eligible_participation,
    create_ineligible_participation,
    create_participation_answer,
    create_draw,
    create_winner,
    create_notification_job,
    create_completed_notification_job,
)


# =========================================================
# CONTEST MODEL TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ContestModelTests(TestCase):

    def test_draft_contest_is_not_open(self):

        contest = create_contest()

        self.assertEqual(
            contest.status,
            Contest.Status.DRAFT,
        )

        self.assertFalse(contest.is_open)

    def test_published_contest_is_open(self):

        contest = create_open_contest()

        self.assertTrue(contest.is_open)
        self.assertFalse(contest.is_upcoming)
        self.assertFalse(contest.has_ended)

    def test_upcoming_contest_is_not_open(self):

        contest = create_upcoming_contest()

        self.assertTrue(contest.is_upcoming)
        self.assertFalse(contest.is_open)

    def test_expired_contest_is_not_open(self):

        contest = create_expired_contest()

        self.assertTrue(contest.has_ended)
        self.assertFalse(contest.is_open)

    def test_closed_contest_is_not_open(self):

        contest = create_closed_contest()

        self.assertFalse(contest.is_open)
        self.assertTrue(contest.has_ended)

    def test_completed_contest_is_not_open(self):

        contest = create_completed_contest()

        self.assertFalse(contest.is_open)

    def test_canceled_contest_is_not_open(self):

        contest = create_contest(
            status=Contest.Status.CANCELED,
        )

        self.assertFalse(contest.is_open)

    def test_contest_slug_must_be_unique(self):

        contest = create_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    slug=contest.slug,
                )

    def test_end_date_must_follow_start_date(self):

        now = timezone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    starts_at=now,
                    ends_at=now - timedelta(hours=1),
                )

    def test_equal_start_and_end_dates_are_rejected(self):

        now = timezone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    starts_at=now,
                    ends_at=now,
                )

    def test_draw_date_cannot_precede_end_date(self):

        now = timezone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    starts_at=now - timedelta(days=1),
                    ends_at=now + timedelta(days=1),
                    draw_at=now,
                )

    def test_draw_date_can_equal_end_date(self):

        ends_at = timezone.now() + timedelta(days=1)

        contest = create_contest(
            ends_at=ends_at,
            draw_at=ends_at,
        )

        self.assertEqual(
            contest.draw_at,
            contest.ends_at,
        )

    def test_draw_date_can_be_null(self):

        contest = create_contest(
            draw_at=None,
        )

        self.assertIsNone(contest.draw_at)

    def test_minimum_score_cannot_exceed_100(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    minimum_score_percentage=101,
                )

    def test_minimum_score_cannot_be_negative(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    minimum_score_percentage=-1,
                )

    def test_minimum_score_can_be_zero(self):

        contest = create_contest(
            minimum_score_percentage=0,
        )

        self.assertEqual(
            contest.minimum_score_percentage,
            0,
        )

    def test_invalid_period_model_validation(self):

        contest = create_contest()

        contest.ends_at = contest.starts_at

        with self.assertRaises(ValidationError) as context:

            contest.clean()

        self.assertIn(
            "ends_at",
            context.exception.message_dict,
        )

    def test_invalid_draw_date_model_validation(self):

        contest = create_contest()

        contest.draw_at = (
            contest.ends_at - timedelta(hours=1)
        )

        with self.assertRaises(ValidationError) as context:

            contest.clean()

        self.assertIn(
            "draw_at",
            context.exception.message_dict,
        )


# =========================================================
# RESULTS FINALIZATION MODEL TESTS
# =========================================================

class ResultsFinalizationModelTests(TestCase):

    def test_completed_contest_is_not_finalized_by_default(self):

        contest = create_completed_contest()

        self.assertFalse(
            contest.results_are_finalized,
        )

    def test_finalized_contest_property(self):

        contest = create_finalized_contest()

        self.assertTrue(
            contest.results_are_finalized,
        )

    def test_draft_contest_cannot_be_finalized(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    results_finalized_at=timezone.now(),
                )

    def test_closed_contest_cannot_be_finalized(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_closed_contest(
                    results_finalized_at=timezone.now(),
                )

    def test_finalization_cannot_precede_contest_end(self):

        now = timezone.now()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_completed_contest(
                    starts_at=now - timedelta(days=7),
                    ends_at=now - timedelta(days=1),
                    results_finalized_at=(
                        now - timedelta(days=2)
                    ),
                )

    def test_future_finalization_is_not_effective(self):

        contest = create_completed_contest(
            results_finalized_at=(
                timezone.now() + timedelta(days=1)
            ),
        )

        self.assertFalse(
            contest.results_are_finalized,
        )

    def test_finalization_operator_requires_timestamp(self):

        operator = create_admin()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_completed_contest(
                    results_finalized_by=operator,
                )

    def test_finalization_operator_can_be_null(self):

        contest = create_finalized_contest()

        self.assertIsNone(
            contest.results_finalized_by,
        )

        self.assertTrue(
            contest.results_are_finalized,
        )


# =========================================================
# SPONSOR MODEL TESTS
# =========================================================

class SponsorModelTests(TestCase):

    def test_external_sponsor_properties(self):

        sponsor = create_sponsor()

        self.assertTrue(sponsor.is_external)

        self.assertFalse(
            sponsor.has_linked_profile,
        )

        self.assertIsNone(
            sponsor.linked_profile_type,
        )

        self.assertEqual(
            sponsor.display_name,
            sponsor.name,
        )

    def test_sponsor_slug_must_be_unique(self):

        sponsor = create_sponsor()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_sponsor(
                    slug=sponsor.slug,
                )

    def test_duplicate_contest_sponsor_is_rejected(self):

        contest = create_contest()

        sponsor = create_sponsor()

        create_contest_sponsor(
            contest=contest,
            sponsor=sponsor,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest_sponsor(
                    contest=contest,
                    sponsor=sponsor,
                )


# =========================================================
# TRANSLATION MODEL TESTS
# =========================================================

class TranslationModelTests(TestCase):

    def test_contest_supports_multiple_languages(self):

        contest = create_contest()

        create_contest_translation(
            contest=contest,
            language="en",
        )

        create_contest_translation(
            contest=contest,
            language="rw",
        )

        self.assertEqual(
            contest.translations.count(),
            2,
        )

    def test_duplicate_contest_language_is_rejected(self):

        contest = create_contest()

        create_contest_translation(
            contest=contest,
            language="en",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest_translation(
                    contest=contest,
                    language="en",
                )


# =========================================================
# PRIZE MODEL TESTS
# =========================================================

class PrizeModelTests(TestCase):

    def test_valid_prize(self):

        contest = create_contest()

        prize = create_prize(
            contest=contest,
            quantity=3,
        )

        self.assertEqual(prize.quantity, 3)

        self.assertEqual(
            prize.contest_id,
            contest.pk,
        )

    def test_prize_quantity_cannot_be_zero(self):

        contest = create_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_prize(
                    contest=contest,
                    quantity=0,
                )

    def test_prize_quantity_cannot_be_negative(self):

        contest = create_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_prize(
                    contest=contest,
                    quantity=-1,
                )

    def test_prize_value_cannot_be_negative(self):

        contest = create_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_prize(
                    contest=contest,
                    estimated_value=Decimal("-1.00"),
                )

    def test_prize_value_can_be_null(self):

        contest = create_contest()

        prize = create_prize(
            contest=contest,
            estimated_value=None,
        )

        self.assertIsNone(
            prize.estimated_value,
        )

    def test_prize_value_can_be_zero(self):

        contest = create_contest()

        prize = create_prize(
            contest=contest,
            estimated_value=Decimal("0.00"),
        )

        self.assertEqual(
            prize.estimated_value,
            Decimal("0.00"),
        )


# =========================================================
# QUESTION AND CHOICE MODEL TESTS
# =========================================================

class QuestionChoiceModelTests(TestCase):

    def setUp(self):

        self.contest = create_contest()

        self.question = create_question(
            contest=self.contest,
        )

    def test_question_points_must_be_positive(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_question(
                    contest=self.contest,
                    points=0,
                )

    def test_question_can_have_multiple_incorrect_choices(self):

        create_choice(
            question=self.question,
            is_correct=False,
        )

        create_choice(
            question=self.question,
            is_correct=False,
        )

        self.assertEqual(
            self.question.choices.count(),
            2,
        )

    def test_question_can_have_one_correct_choice(self):

        create_choice(
            question=self.question,
            is_correct=True,
        )

        self.assertEqual(
            self.question.choices.filter(
                is_correct=True,
            ).count(),
            1,
        )

    def test_question_cannot_have_two_correct_choices(self):

        create_choice(
            question=self.question,
            is_correct=True,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_choice(
                    question=self.question,
                    is_correct=True,
                )

    def test_different_questions_can_have_correct_choices(self):

        second_question = create_question(
            contest=self.contest,
        )

        create_choice(
            question=self.question,
            is_correct=True,
        )

        create_choice(
            question=second_question,
            is_correct=True,
        )

        self.assertEqual(
            self.question.choices.filter(
                is_correct=True,
            ).count(),
            1,
        )

        self.assertEqual(
            second_question.choices.filter(
                is_correct=True,
            ).count(),
            1,
        )


# =========================================================
# PARTICIPATION MODEL TESTS
# =========================================================

class ParticipationModelTests(TestCase):

    def setUp(self):

        self.contest = create_open_contest()

        self.user = create_user()

    def test_valid_participation(self):

        participation = create_eligible_participation(
            contest=self.contest,
            user=self.user,
        )

        self.assertEqual(
            participation.score,
            5,
        )

        self.assertEqual(
            participation.score_percentage,
            Decimal("100.00"),
        )

        self.assertTrue(
            participation.is_eligible,
        )

    def test_duplicate_participation_is_rejected(self):

        create_participation(
            contest=self.contest,
            user=self.user,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation(
                    contest=self.contest,
                    user=self.user,
                )

    def test_user_can_participate_in_multiple_contests(self):

        second_contest = create_open_contest()

        create_participation(
            contest=self.contest,
            user=self.user,
        )

        create_participation(
            contest=second_contest,
            user=self.user,
        )

        self.assertEqual(
            self.user.contest_participations.count(),
            2,
        )

    def test_score_cannot_exceed_maximum(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation(
                    contest=self.contest,
                    score=6,
                    maximum_score=5,
                    score_percentage=Decimal("100.00"),
                )

    def test_percentage_cannot_exceed_100(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation(
                    contest=self.contest,
                    score_percentage=Decimal("101.00"),
                )

    def test_percentage_cannot_be_negative(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation(
                    contest=self.contest,
                    score_percentage=Decimal("-1.00"),
                )

    def test_eligible_participant_must_accept_rules(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation(
                    contest=self.contest,
                    accepted_rules=False,
                    is_eligible=True,
                )

    def test_ineligible_participant_can_be_saved(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        self.assertFalse(
            participation.is_eligible,
        )

    def test_contest_with_participations_cannot_be_deleted(self):

        create_participation(
            contest=self.contest,
        )

        with self.assertRaises(ProtectedError):

            self.contest.delete()

    def test_user_with_participations_cannot_be_deleted(self):

        create_participation(
            contest=self.contest,
            user=self.user,
        )

        with self.assertRaises(ProtectedError):

            self.user.delete()


# =========================================================
# PARTICIPATION ANSWER MODEL TESTS
# =========================================================

class ParticipationAnswerModelTests(TestCase):

    def setUp(self):

        self.contest = create_open_contest()

        self.participation = create_participation(
            contest=self.contest,
        )

        self.question = create_question(
            contest=self.contest,
            points=2,
        )

        self.correct_choice = create_choice(
            question=self.question,
            is_correct=True,
        )

        self.incorrect_choice = create_choice(
            question=self.question,
            is_correct=False,
        )

    def test_valid_correct_answer(self):

        answer = create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.correct_choice,
        )

        self.assertTrue(answer.is_correct)

        self.assertEqual(
            answer.points_awarded,
            2,
        )

    def test_valid_incorrect_answer(self):

        answer = create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.incorrect_choice,
        )

        self.assertFalse(answer.is_correct)

        self.assertEqual(
            answer.points_awarded,
            0,
        )

    def test_duplicate_question_answer_is_rejected(self):

        create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.correct_choice,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation_answer(
                    participation=self.participation,
                    question=self.question,
                    selected_choice=self.incorrect_choice,
                )

    def test_incorrect_answer_cannot_award_points(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_participation_answer(
                    participation=self.participation,
                    question=self.question,
                    selected_choice=self.incorrect_choice,
                    points_awarded=1,
                )

    def test_choice_must_belong_to_question(self):

        answer = create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.correct_choice,
        )

        another_question = create_question(
            contest=self.contest,
        )

        answer.selected_choice = create_choice(
            question=another_question,
        )

        with self.assertRaises(ValidationError) as context:

            answer.clean()

        self.assertIn(
            "selected_choice",
            context.exception.message_dict,
        )

    def test_question_must_belong_to_participation_contest(self):

        answer = create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.correct_choice,
        )

        another_contest = create_contest()

        another_question = create_question(
            contest=another_contest,
            points=2,
        )

        answer.question = another_question

        answer.selected_choice = create_choice(
            question=another_question,
            is_correct=True,
        )

        with self.assertRaises(ValidationError) as context:

            answer.clean()

        self.assertIn(
            "question",
            context.exception.message_dict,
        )

    def test_awarded_points_cannot_exceed_question_points(self):

        answer = create_participation_answer(
            participation=self.participation,
            question=self.question,
            selected_choice=self.correct_choice,
        )

        answer.points_awarded = 3

        with self.assertRaises(ValidationError) as context:

            answer.clean()

        self.assertIn(
            "points_awarded",
            context.exception.message_dict,
        )


# =========================================================
# DRAW MODEL TESTS
# =========================================================

class DrawModelTests(TestCase):

    def test_valid_draw(self):

        contest = create_completed_contest()

        draw = create_draw(
            contest=contest,
            eligible_participants_count=10,
            winners_count=3,
        )

        self.assertEqual(
            draw.winners_count,
            3,
        )

    def test_winners_cannot_exceed_eligible_participants(self):

        contest = create_completed_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_draw(
                    contest=contest,
                    eligible_participants_count=2,
                    winners_count=3,
                )

    def test_draw_can_have_zero_winners(self):

        contest = create_completed_contest()

        draw = create_draw(
            contest=contest,
            eligible_participants_count=0,
            winners_count=0,
        )

        self.assertEqual(
            draw.winners_count,
            0,
        )


# =========================================================
# WINNER MODEL TESTS
# =========================================================

class WinnerModelTests(TestCase):

    def setUp(self):

        self.contest = create_completed_contest()

        self.draw = create_draw(
            contest=self.contest,
        )

        self.participation = create_eligible_participation(
            contest=self.contest,
        )

        self.prize = create_prize(
            contest=self.contest,
        )

    def test_valid_winner(self):

        winner = create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
        )

        winner.full_clean()

        self.assertEqual(
            winner.status,
            Winner.Status.SELECTED,
        )

        self.assertFalse(
            winner.is_published,
        )

    def test_duplicate_active_winner_is_rejected(self):

        create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_winner(
                    draw=self.draw,
                    participation=self.participation,
                    prize=self.prize,
                )

    def test_disqualified_winner_does_not_violate_unique_constraint(self):

        create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
            status=Winner.Status.DISQUALIFIED,
        )

        winner = create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
        )

        self.assertEqual(
            winner.status,
            Winner.Status.SELECTED,
        )

    def test_winner_participation_must_belong_to_contest(self):

        another_contest = create_completed_contest()

        another_participation = (
            create_eligible_participation(
                contest=another_contest,
            )
        )

        winner = Winner(
            draw=self.draw,
            participation=another_participation,
            prize=self.prize,
        )

        with self.assertRaises(ValidationError) as context:

            winner.clean()

        self.assertIn(
            "participation",
            context.exception.message_dict,
        )

    def test_winner_must_be_eligible(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        winner = Winner(
            draw=self.draw,
            participation=participation,
            prize=self.prize,
        )

        with self.assertRaises(ValidationError) as context:

            winner.clean()

        self.assertIn(
            "participation",
            context.exception.message_dict,
        )

    def test_winner_prize_must_belong_to_contest(self):

        another_contest = create_completed_contest()

        another_prize = create_prize(
            contest=another_contest,
        )

        winner = Winner(
            draw=self.draw,
            participation=self.participation,
            prize=another_prize,
        )

        with self.assertRaises(ValidationError) as context:

            winner.clean()

        self.assertIn(
            "prize",
            context.exception.message_dict,
        )

    def test_assigned_prize_cannot_be_deleted(self):

        create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
        )

        with self.assertRaises(ProtectedError):

            self.prize.delete()

    def test_draw_with_winner_cannot_be_deleted(self):

        create_winner(
            draw=self.draw,
            participation=self.participation,
            prize=self.prize,
        )

        with self.assertRaises(ProtectedError):

            self.draw.delete()


# =========================================================
# NOTIFICATION JOB MODEL TESTS
# =========================================================

class NotificationJobModelTests(TestCase):

    def setUp(self):

        self.contest = create_closed_contest()

        self.Job = ContestNotificationJob

    def test_default_notification_job_status(self):

        job = create_notification_job(
            contest=self.contest,
        )

        self.assertEqual(
            job.status,
            self.Job.Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.processed_count, 0)
        self.assertEqual(job.created_count, 0)
        self.assertEqual(job.last_participation_id, 0)

    def test_duplicate_notification_job_is_rejected(self):

        create_notification_job(
            contest=self.contest,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                )

    def test_contest_can_have_two_distinct_job_types(self):

        create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CLOSURE,
        )

        create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.RESULTS,
        )

        self.assertEqual(
            self.contest.notification_jobs.count(),
            2,
        )

    def test_invalid_job_type_is_rejected(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type="invalid",
                )

    def test_invalid_job_status_is_rejected(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    status="invalid",
                )

    def test_job_counters_must_be_consistent(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    processed_count=10,
                    created_count=5,
                    existing_count=2,
                    skipped_count=1,
                )

    def test_valid_job_counters(self):

        job = create_notification_job(
            contest=self.contest,
            processed_count=10,
            created_count=7,
            existing_count=2,
            skipped_count=1,
        )

        self.assertEqual(
            job.processed_count,
            (
                job.created_count
                + job.existing_count
                + job.skipped_count
            ),
        )

    def test_completed_job_requires_completion_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    status=self.Job.Status.COMPLETED,
                    started_at=timezone.now(),
                    completed_at=None,
                )

    def test_completed_job_requires_start_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    status=self.Job.Status.COMPLETED,
                    started_at=None,
                    completed_at=timezone.now(),
                )

    def test_pending_job_cannot_have_completion_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    status=self.Job.Status.PENDING,
                    completed_at=timezone.now(),
                )

    def test_processing_job_requires_start_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    status=self.Job.Status.PROCESSING,
                    started_at=None,
                )

    def test_failures_cannot_exceed_attempts(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    attempts=1,
                    consecutive_failures=2,
                )

    def test_valid_completed_job(self):

        job = create_completed_notification_job(
            contest=self.contest,
        )

        self.assertEqual(
            job.status,
            self.Job.Status.COMPLETED,
        )

        self.assertIsNotNone(job.started_at)
        self.assertIsNotNone(job.completed_at)

    def test_contest_with_notification_job_cannot_be_deleted(self):

        create_notification_job(
            contest=self.contest,
        )

        with self.assertRaises(ProtectedError):

            self.contest.delete()

# =========================================================
# CONTEST CANCELLATION MODEL TESTS
# =========================================================

class ContestCancellationModelTests(TestCase):

    def test_default_cancellation_metadata(self):

        contest = create_open_contest()

        self.assertIsNone(contest.canceled_at)
        self.assertIsNone(contest.canceled_by_id)
        self.assertEqual(contest.cancellation_reason, "")

    def test_valid_cancellation_metadata(self):

        operator = create_admin()
        canceled_at = timezone.now()

        contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=canceled_at,
            canceled_by=operator,
            cancellation_reason="Operational issue",
        )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertEqual(
            contest.canceled_at,
            canceled_at,
        )

        self.assertEqual(
            contest.canceled_by_id,
            operator.pk,
        )

        self.assertEqual(
            contest.cancellation_reason,
            "Operational issue",
        )

        self.assertFalse(contest.is_open)
        self.assertFalse(contest.results_are_finalized)

    def test_legacy_canceled_contest_without_metadata(self):

        contest = create_contest(
            status=Contest.Status.CANCELED,
        )

        self.assertIsNone(contest.canceled_at)
        self.assertIsNone(contest.canceled_by_id)
        self.assertEqual(contest.cancellation_reason, "")

        self.assertFalse(contest.is_open)
        self.assertFalse(contest.is_upcoming)

    def test_cancellation_metadata_requires_canceled_status(self):

        operator = create_admin()

        for status in (
            Contest.Status.DRAFT,
            Contest.Status.PUBLISHED,
            Contest.Status.CLOSED,
            Contest.Status.COMPLETED,
        ):

            with self.subTest(status=status):

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():

                        create_contest(
                            status=status,
                            canceled_at=timezone.now(),
                            canceled_by=operator,
                            cancellation_reason="Invalid status",
                        )

    def test_cancellation_operator_requires_timestamp(self):

        operator = create_admin()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    status=Contest.Status.CANCELED,
                    canceled_by=operator,
                )

    def test_cancellation_reason_requires_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    status=Contest.Status.CANCELED,
                    cancellation_reason="Missing timestamp",
                )

    def test_cancellation_timestamp_requires_reason(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_contest(
                    status=Contest.Status.CANCELED,
                    canceled_at=timezone.now(),
                    cancellation_reason="",
                )

    def test_cancellation_operator_can_be_null(self):

        contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=timezone.now(),
            canceled_by=None,
            cancellation_reason="Historical cancellation",
        )

        self.assertIsNone(contest.canceled_by_id)
        self.assertIsNotNone(contest.canceled_at)

    def test_deleted_operator_preserves_cancellation_metadata(self):

        operator = create_admin()
        canceled_at = timezone.now()

        contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=canceled_at,
            canceled_by=operator,
            cancellation_reason="Administrative cancellation",
        )

        operator.delete()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

        self.assertIsNone(contest.canceled_by_id)

        self.assertEqual(
            contest.canceled_at,
            canceled_at,
        )

        self.assertEqual(
            contest.cancellation_reason,
            "Administrative cancellation",
        )

    def test_recorded_cancellation_cannot_change_to_published(self):

        contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=timezone.now(),
            cancellation_reason="Recorded cancellation",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                Contest.objects.filter(
                    pk=contest.pk,
                ).update(
                    status=Contest.Status.PUBLISHED,
                )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CANCELED,
        )

    def test_finalized_contest_cannot_change_to_canceled(self):

        contest = create_finalized_contest()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                Contest.objects.filter(
                    pk=contest.pk,
                ).update(
                    status=Contest.Status.CANCELED,
                    canceled_at=timezone.now(),
                    cancellation_reason="Invalid cancellation",
                )

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertTrue(contest.results_are_finalized)

    def test_canceled_upcoming_contest_is_not_upcoming(self):

        contest = create_upcoming_contest()

        Contest.objects.filter(
            pk=contest.pk,
        ).update(
            status=Contest.Status.CANCELED,
            canceled_at=timezone.now(),
            cancellation_reason="Event canceled",
        )

        contest.refresh_from_db()

        self.assertFalse(contest.is_open)
        self.assertFalse(contest.is_upcoming)
        self.assertFalse(contest.has_ended)

    def test_cancellation_metadata_fields_are_not_editable(self):

        for field_name in (
            "canceled_at",
            "canceled_by",
            "cancellation_reason",
        ):

            with self.subTest(field=field_name):

                field = Contest._meta.get_field(
                    field_name,
                )

                self.assertFalse(field.editable)

    def test_cancellation_reason_maximum_length(self):

        field = Contest._meta.get_field(
            "cancellation_reason",
        )

        self.assertEqual(field.max_length, 2000)

        contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=timezone.now(),
            cancellation_reason="x" * 2000,
        )

        contest.refresh_from_db()

        self.assertEqual(
            len(contest.cancellation_reason),
            2000,
        )

# =========================================================
# CANCELLATION NOTIFICATION JOB MODEL TESTS
# =========================================================

class CancellationNotificationJobModelTests(TestCase):

    def setUp(self):

        self.contest = create_contest(
            status=Contest.Status.CANCELED,
            canceled_at=timezone.now(),
            cancellation_reason="Test cancellation",
        )

        self.Job = ContestNotificationJob

    def test_valid_cancellation_job(self):

        job = create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.job_type,
            self.Job.JobType.CANCELLATION,
        )

        self.assertEqual(
            job.status,
            self.Job.Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.processed_count, 0)
        self.assertEqual(job.last_participation_id, 0)

        self.assertIsNone(job.started_at)
        self.assertIsNone(job.completed_at)

    def test_duplicate_cancellation_job_is_rejected(self):

        create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type=self.Job.JobType.CANCELLATION,
                )

    def test_three_distinct_job_types_can_coexist(self):

        for job_type in (
            self.Job.JobType.CLOSURE,
            self.Job.JobType.RESULTS,
            self.Job.JobType.CANCELLATION,
        ):

            create_notification_job(
                contest=self.contest,
                job_type=job_type,
            )

        self.assertEqual(
            self.contest.notification_jobs.count(),
            3,
        )

    def test_different_contests_can_have_cancellation_jobs(self):

        second_contest = create_contest(
            status=Contest.Status.CANCELED,
        )

        first = create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        second = create_notification_job(
            contest=second_contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        self.assertNotEqual(first.pk, second.pk)

    def test_canceled_job_without_start_timestamp(self):

        job = create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CLOSURE,
            status=self.Job.Status.CANCELED,
        )

        self.assertEqual(
            job.status,
            self.Job.Status.CANCELED,
        )

        self.assertIsNone(job.started_at)
        self.assertIsNone(job.completed_at)

        self.assertEqual(job.attempts, 0)

    def test_canceled_job_can_preserve_previous_progress(self):

        job = create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CLOSURE,
            status=self.Job.Status.CANCELED,
            started_at=timezone.now()-timedelta(minutes=5),
            attempts=3,
            consecutive_failures=1,
            last_error="RuntimeError",
            last_participation_id=25,
            processed_count=10,
            created_count=7,
            existing_count=2,
            skipped_count=1,
        )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            self.Job.Status.CANCELED,
        )

        self.assertEqual(job.attempts, 3)
        self.assertEqual(job.consecutive_failures, 1)
        self.assertEqual(job.last_error, "RuntimeError")
        self.assertEqual(job.last_participation_id, 25)

        self.assertEqual(job.processed_count, 10)
        self.assertEqual(job.created_count, 7)
        self.assertEqual(job.existing_count, 2)
        self.assertEqual(job.skipped_count, 1)

        self.assertIsNotNone(job.started_at)
        self.assertIsNone(job.completed_at)

    def test_canceled_job_cannot_have_completion_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type=self.Job.JobType.CLOSURE,
                    status=self.Job.Status.CANCELED,
                    started_at=timezone.now(),
                    completed_at=timezone.now(),
                )

    def test_canceled_job_requires_consistent_counters(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type=self.Job.JobType.CLOSURE,
                    status=self.Job.Status.CANCELED,
                    processed_count=10,
                    created_count=3,
                    existing_count=2,
                    skipped_count=1,
                )

    def test_canceled_job_failures_cannot_exceed_attempts(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type=self.Job.JobType.CLOSURE,
                    status=self.Job.Status.CANCELED,
                    attempts=1,
                    consecutive_failures=2,
                )

    def test_completed_cancellation_job_is_valid(self):

        job = create_completed_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        self.assertEqual(
            job.status,
            self.Job.Status.COMPLETED,
        )

        self.assertEqual(
            job.job_type,
            self.Job.JobType.CANCELLATION,
        )

        self.assertIsNotNone(job.started_at)
        self.assertIsNotNone(job.completed_at)

    def test_completed_cancellation_job_requires_timestamp(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                create_notification_job(
                    contest=self.contest,
                    job_type=self.Job.JobType.CANCELLATION,
                    status=self.Job.Status.COMPLETED,
                    started_at=timezone.now(),
                    completed_at=None,
                )

    def test_cancellation_job_protects_contest_from_deletion(self):

        create_notification_job(
            contest=self.contest,
            job_type=self.Job.JobType.CANCELLATION,
        )

        with self.assertRaises(ProtectedError):

            self.contest.delete()

 # =========================================================
# CANCELLATION RECONCILIATION CURSOR MODEL TESTS
# =========================================================

class CancellationReconciliationCursorModelTests(TestCase):

    def setUp(self):

        self.Cursor = ContestReconciliationCursor

    def test_cancellation_jobs_scope_is_valid(self):

        cursor = self.Cursor.objects.create(
            scope=self.Cursor.Scope.CANCELLATION_JOBS,
        )

        cursor.refresh_from_db()

        self.assertEqual(
            cursor.scope,
            self.Cursor.Scope.CANCELLATION_JOBS,
        )

        self.assertEqual(
            cursor.last_processed_id,
            0,
        )

    def test_cancellation_notification_scope_is_valid(self):

        cursor = self.Cursor.objects.create(
            scope=self.Cursor.Scope.CANCELLATION_NOTIFICATION,
        )

        cursor.refresh_from_db()

        self.assertEqual(
            cursor.scope,
            self.Cursor.Scope.CANCELLATION_NOTIFICATION,
        )

        self.assertEqual(
            cursor.last_processed_id,
            0,
        )

    def test_cancellation_scopes_are_independent(self):

        jobs_cursor = self.Cursor.objects.create(
            scope=self.Cursor.Scope.CANCELLATION_JOBS,
            last_processed_id=10,
        )

        notifications_cursor = self.Cursor.objects.create(
            scope=self.Cursor.Scope.CANCELLATION_NOTIFICATION,
            last_processed_id=50,
        )

        self.assertNotEqual(
            jobs_cursor.pk,
            notifications_cursor.pk,
        )

        self.assertEqual(
            jobs_cursor.last_processed_id,
            10,
        )

        self.assertEqual(
            notifications_cursor.last_processed_id,
            50,
        )

    def test_duplicate_cancellation_scope_is_rejected(self):

        for scope in (
            self.Cursor.Scope.CANCELLATION_JOBS,
            self.Cursor.Scope.CANCELLATION_NOTIFICATION,
        ):

            with self.subTest(scope=scope):

                self.Cursor.objects.create(
                    scope=scope,
                )

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():

                        self.Cursor.objects.create(
                            scope=scope,
                        )

    def test_invalid_cursor_scope_is_rejected(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                self.Cursor.objects.create(
                    scope="invalid_scope",
                )

    def test_cancellation_cursor_progress_is_persisted(self):

        cursor = self.Cursor.objects.create(
            scope=self.Cursor.Scope.CANCELLATION_NOTIFICATION,
        )

        cursor.last_processed_id = 125

        cursor.save(
            update_fields=[
                "last_processed_id",
                "updated_at",
            ],
        )

        cursor.refresh_from_db()

        self.assertEqual(
            cursor.last_processed_id,
            125,
        )
