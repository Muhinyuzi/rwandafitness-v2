from dataclasses import FrozenInstanceError
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from contests.models import (
    Contest,
    ContestEvent,
    Participation,
    ParticipationAnswer,
)

from contests.services.scoring import (
    ScoredAnswer,
    QuizScoreResult,
    calculate_score_percentage,
    score_quiz,
)

from contests.services.participation import (
    submit_quiz_participation,
)

from .factories import (
    create_user,
    create_contest,
    create_question,
    create_choice,
    create_question_with_choices,
    create_quiz,
)


# =========================================================
# SCORE PERCENTAGE TESTS
# =========================================================

class ScorePercentageTests(SimpleTestCase):

    def test_perfect_score(self):

        self.assertEqual(
            calculate_score_percentage(10, 10),
            Decimal("100.00"),
        )

    def test_zero_score(self):

        self.assertEqual(
            calculate_score_percentage(0, 10),
            Decimal("0.00"),
        )

    def test_half_score(self):

        self.assertEqual(
            calculate_score_percentage(5, 10),
            Decimal("50.00"),
        )

    def test_fractional_percentage_rounds_down(self):

        self.assertEqual(
            calculate_score_percentage(1, 3),
            Decimal("33.33"),
        )

    def test_fractional_percentage_rounds_up(self):

        self.assertEqual(
            calculate_score_percentage(2, 3),
            Decimal("66.67"),
        )

    def test_round_half_up(self):

        self.assertEqual(
            calculate_score_percentage(1, 32),
            Decimal("3.13"),
        )

    def test_percentage_has_two_decimal_places(self):

        percentage = calculate_score_percentage(
            1,
            2,
        )

        self.assertEqual(
            percentage.as_tuple().exponent,
            -2,
        )

    def test_zero_maximum_score_is_rejected(self):

        with self.assertRaises(ValidationError):

            calculate_score_percentage(0, 0)

    def test_negative_maximum_score_is_rejected(self):

        with self.assertRaises(ValidationError):

            calculate_score_percentage(0, -1)

    def test_negative_score_is_rejected(self):

        with self.assertRaises(ValidationError):

            calculate_score_percentage(-1, 10)

    def test_score_above_maximum_is_rejected(self):

        with self.assertRaises(ValidationError):

            calculate_score_percentage(11, 10)

    def test_large_scores(self):

        self.assertEqual(
            calculate_score_percentage(
                750000,
                1000000,
            ),
            Decimal("75.00"),
        )


# =========================================================
# SCORING RESULT TESTS
# =========================================================

class ScoringResultTests(SimpleTestCase):

    def test_scored_answer_is_immutable(self):

        answer = ScoredAnswer(
            question_id=1,
            selected_choice_id=2,
            is_correct=True,
            points_awarded=5,
        )

        with self.assertRaises(FrozenInstanceError):

            answer.points_awarded = 10

    def test_quiz_score_result_is_immutable(self):

        result = QuizScoreResult(
            score=5,
            maximum_score=5,
            score_percentage=Decimal("100.00"),
            is_eligible=True,
            correct_answers_count=1,
            total_questions_count=1,
            answers=(),
        )

        with self.assertRaises(FrozenInstanceError):

            result.score = 10


# =========================================================
# QUIZ SCORING TESTS
# =========================================================

class QuizScoringTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.quiz = create_quiz(
            question_count=5,
            points_per_question=2,
        )

        cls.contest = cls.quiz["contest"]

        cls.questions = cls.quiz["questions"]

        cls.correct_choices = cls.quiz["correct_choices"]

        cls.incorrect_choices = cls.quiz["incorrect_choices"]

        cls.correct_answers = {
            question.pk: choice.pk
            for question, choice in zip(
                cls.questions,
                cls.correct_choices,
            )
        }

        cls.incorrect_answers = {
            question.pk: choice.pk
            for question, choice in zip(
                cls.questions,
                cls.incorrect_choices,
            )
        }

    def test_perfect_score(self):

        result = score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        self.assertIsInstance(
            result,
            QuizScoreResult,
        )

        self.assertEqual(result.score, 10)
        self.assertEqual(result.maximum_score, 10)

        self.assertEqual(
            result.score_percentage,
            Decimal("100.00"),
        )

        self.assertTrue(result.is_eligible)

        self.assertEqual(
            result.correct_answers_count,
            5,
        )

        self.assertEqual(
            result.total_questions_count,
            5,
        )

    def test_all_answers_incorrect(self):

        result = score_quiz(
            contest=self.contest,
            answers=self.incorrect_answers,
        )

        self.assertEqual(result.score, 0)
        self.assertEqual(result.maximum_score, 10)

        self.assertEqual(
            result.score_percentage,
            Decimal("0.00"),
        )

        self.assertFalse(result.is_eligible)

        self.assertEqual(
            result.correct_answers_count,
            0,
        )

    def test_partial_score(self):

        answers = self.correct_answers.copy()

        answers[self.questions[0].pk] = (
            self.incorrect_choices[0].pk
        )

        result = score_quiz(
            contest=self.contest,
            answers=answers,
        )

        self.assertEqual(result.score, 8)

        self.assertEqual(
            result.score_percentage,
            Decimal("80.00"),
        )

        self.assertEqual(
            result.correct_answers_count,
            4,
        )

        self.assertFalse(result.is_eligible)

    def test_scored_answers_are_returned_as_tuple(self):

        result = score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        self.assertIsInstance(
            result.answers,
            tuple,
        )

        self.assertEqual(
            len(result.answers),
            5,
        )

        for answer in result.answers:

            self.assertIsInstance(
                answer,
                ScoredAnswer,
            )

    def test_correct_answer_details(self):

        result = score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        for answer in result.answers:

            self.assertTrue(answer.is_correct)

            self.assertEqual(
                answer.points_awarded,
                2,
            )

            self.assertEqual(
                answer.selected_choice_id,
                self.correct_answers[answer.question_id],
            )

    def test_incorrect_answer_details(self):

        result = score_quiz(
            contest=self.contest,
            answers=self.incorrect_answers,
        )

        for answer in result.answers:

            self.assertFalse(answer.is_correct)

            self.assertEqual(
                answer.points_awarded,
                0,
            )

            self.assertEqual(
                answer.selected_choice_id,
                self.incorrect_answers[answer.question_id],
            )

    def test_answers_follow_question_display_order(self):

        answers = dict(
            reversed(
                list(self.correct_answers.items())
            )
        )

        result = score_quiz(
            contest=self.contest,
            answers=answers,
        )

        self.assertEqual(
            [
                answer.question_id
                for answer in result.answers
            ],
            [
                question.pk
                for question in self.questions
            ],
        )

    def test_scoring_does_not_create_participation(self):

        score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        self.assertFalse(
            self.contest.participations.exists(),
        )

    def test_scoring_does_not_create_events(self):

        score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        self.assertFalse(
            self.contest.events.exists(),
        )

    def test_repeated_scoring_returns_same_result(self):

        first_result = score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        second_result = score_quiz(
            contest=self.contest,
            answers=self.correct_answers,
        )

        self.assertEqual(
            first_result,
            second_result,
        )


# =========================================================
# WEIGHTED QUESTIONS
# =========================================================

class WeightedScoringTests(TestCase):

    def test_questions_with_different_point_values(self):

        contest = create_contest()

        first, first_correct, first_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=1,
            )
        )

        second, second_correct, second_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=3,
            )
        )

        third, third_correct, third_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=6,
            )
        )

        result = score_quiz(
            contest=contest,
            answers={
                first.pk: first_correct.pk,
                second.pk: second_incorrect.pk,
                third.pk: third_correct.pk,
            },
        )

        self.assertEqual(result.score, 7)
        self.assertEqual(result.maximum_score, 10)

        self.assertEqual(
            result.score_percentage,
            Decimal("70.00"),
        )

        self.assertEqual(
            result.correct_answers_count,
            2,
        )

        self.assertEqual(
            result.total_questions_count,
            3,
        )

    def test_percentage_is_based_on_points_not_answer_count(self):

        contest = create_contest()

        first, first_correct, first_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=1,
            )
        )

        second, second_correct, second_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=9,
            )
        )

        result = score_quiz(
            contest=contest,
            answers={
                first.pk: first_incorrect.pk,
                second.pk: second_correct.pk,
            },
        )

        self.assertEqual(
            result.correct_answers_count,
            1,
        )

        self.assertEqual(
            result.total_questions_count,
            2,
        )

        self.assertEqual(
            result.score_percentage,
            Decimal("90.00"),
        )


# =========================================================
# ELIGIBILITY TESTS
# =========================================================

class ScoreEligibilityTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.quiz = create_quiz(
            question_count=5,
        )

        cls.contest = cls.quiz["contest"]

        cls.questions = cls.quiz["questions"]

        cls.correct_choices = cls.quiz["correct_choices"]

        cls.incorrect_choices = cls.quiz["incorrect_choices"]

    def build_answers(self, correct_count):

        return {
            question.pk: (
                self.correct_choices[index].pk
                if index < correct_count
                else self.incorrect_choices[index].pk
            )
            for index, question in enumerate(
                self.questions,
            )
        }

    def test_score_equal_to_threshold(self):

        self.contest.minimum_score_percentage = 80

        result = score_quiz(
            contest=self.contest,
            answers=self.build_answers(4),
        )

        self.assertTrue(result.is_eligible)

    def test_score_above_threshold(self):

        self.contest.minimum_score_percentage = 60

        result = score_quiz(
            contest=self.contest,
            answers=self.build_answers(4),
        )

        self.assertTrue(result.is_eligible)

    def test_score_below_threshold(self):

        self.contest.minimum_score_percentage = 81

        result = score_quiz(
            contest=self.contest,
            answers=self.build_answers(4),
        )

        self.assertFalse(result.is_eligible)

    def test_zero_threshold_accepts_zero_score(self):

        self.contest.minimum_score_percentage = 0

        result = score_quiz(
            contest=self.contest,
            answers=self.build_answers(0),
        )

        self.assertEqual(result.score, 0)

        self.assertTrue(result.is_eligible)

    def test_hundred_percent_threshold_requires_perfect_score(self):

        self.contest.minimum_score_percentage = 100

        result = score_quiz(
            contest=self.contest,
            answers=self.build_answers(4),
        )

        self.assertFalse(result.is_eligible)

    def test_rounded_percentage_does_not_grant_eligibility(self):

        contest = create_contest(
            minimum_score_percentage=100,
        )

        first, first_correct, first_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=19999,
            )
        )

        second, second_correct, second_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=1,
            )
        )

        result = score_quiz(
            contest=contest,
            answers={
                first.pk: first_correct.pk,
                second.pk: second_incorrect.pk,
            },
        )

        self.assertEqual(
            result.score,
            19999,
        )

        self.assertEqual(
            result.maximum_score,
            20000,
        )

        self.assertEqual(
            result.score_percentage,
            Decimal("100.00"),
        )

        self.assertFalse(
            result.is_eligible,
        )

    def test_rounding_does_not_grant_eligibility_at_lower_threshold(self):

        contest = create_contest(
            minimum_score_percentage=80,
        )

        first, first_correct, first_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=15999,
            )
        )

        second, second_correct, second_incorrect = (
            create_question_with_choices(
                contest=contest,
                points=4001,
            )
        )

        result = score_quiz(
            contest=contest,
            answers={
                first.pk: first_correct.pk,
                second.pk: second_incorrect.pk,
            },
        )

        self.assertEqual(
            result.score_percentage,
            Decimal("80.00"),
        )

        self.assertFalse(
            result.is_eligible,
        )


# =========================================================
# INVALID ANSWERS
# =========================================================

class InvalidQuizAnswersTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.quiz = create_quiz(
            question_count=3,
        )

        cls.contest = cls.quiz["contest"]

        cls.questions = cls.quiz["questions"]

        cls.correct_choices = cls.quiz["correct_choices"]

        cls.answers = {
            question.pk: choice.pk
            for question, choice in zip(
                cls.questions,
                cls.correct_choices,
            )
        }

    def test_empty_answers_are_rejected(self):

        with self.assertRaisesMessage(
            ValidationError,
            "All contest questions must be answered.",
        ):

            score_quiz(
                contest=self.contest,
                answers={},
            )

    def test_missing_question_is_rejected(self):

        answers = self.answers.copy()

        del answers[self.questions[0].pk]

        with self.assertRaisesMessage(
            ValidationError,
            "All contest questions must be answered.",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_unknown_question_is_rejected(self):

        answers = self.answers.copy()

        answers[-1] = -1

        with self.assertRaisesMessage(
            ValidationError,
            "do not belong to this contest.",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_question_from_another_contest_is_rejected(self):

        another_contest = create_contest()

        question, correct, incorrect = (
            create_question_with_choices(
                contest=another_contest,
            )
        )

        answers = self.answers.copy()

        answers[question.pk] = correct.pk

        with self.assertRaisesMessage(
            ValidationError,
            "do not belong to this contest.",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_missing_and_unknown_questions_are_reported(self):

        answers = self.answers.copy()

        del answers[self.questions[0].pk]

        answers[-1] = -1

        with self.assertRaises(ValidationError) as context:

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

        self.assertEqual(
            len(context.exception.messages),
            2,
        )

        self.assertIn(
            "All contest questions must be answered.",
            context.exception.messages,
        )

        self.assertIn(
            "One or more submitted questions "
            "do not belong to this contest.",
            context.exception.messages,
        )

    def test_nonexistent_choice_is_rejected(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = -1

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid choice for question",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_choice_from_another_question_is_rejected(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = (
            self.correct_choices[1].pk
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid choice for question",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_choice_from_another_contest_is_rejected(self):

        another_contest = create_contest()

        question, correct, incorrect = (
            create_question_with_choices(
                contest=another_contest,
            )
        )

        answers = self.answers.copy()

        answers[self.questions[0].pk] = correct.pk

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid choice for question",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_null_choice_is_rejected(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = None

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid choice for question",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )

    def test_string_choice_id_is_rejected(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = str(
            self.correct_choices[0].pk,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid choice for question",
        ):

            score_quiz(
                contest=self.contest,
                answers=answers,
            )


# =========================================================
# INVALID QUIZ CONFIGURATION
# =========================================================

class InvalidQuizConfigurationTests(TestCase):

    def test_giveaway_cannot_be_scored(self):

        contest = create_contest(
            contest_type=Contest.ContestType.GIVEAWAY,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Only quiz contests can be scored.",
        ):

            score_quiz(
                contest=contest,
                answers={},
            )

    def test_challenge_cannot_be_scored(self):

        contest = create_contest(
            contest_type=Contest.ContestType.CHALLENGE,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Only quiz contests can be scored.",
        ):

            score_quiz(
                contest=contest,
                answers={},
            )

    def test_quiz_without_questions_is_rejected(self):

        contest = create_contest()

        with self.assertRaisesMessage(
            ValidationError,
            "This contest has no questions.",
        ):

            score_quiz(
                contest=contest,
                answers={},
            )

    def test_negative_threshold_is_rejected(self):

        contest = create_contest()

        contest.minimum_score_percentage = -1

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid minimum score percentage.",
        ):

            score_quiz(
                contest=contest,
                answers={},
            )

    def test_threshold_above_100_is_rejected(self):

        contest = create_contest()

        contest.minimum_score_percentage = 101

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid minimum score percentage.",
        ):

            score_quiz(
                contest=contest,
                answers={},
            )

    def test_question_without_choices_is_rejected(self):

        contest = create_contest()

        question = create_question(
            contest=contest,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid question choices configuration.",
        ):

            score_quiz(
                contest=contest,
                answers={
                    question.pk: -1,
                },
            )

    def test_question_with_only_one_choice_is_rejected(self):

        contest = create_contest()

        question = create_question(
            contest=contest,
        )

        choice = create_choice(
            question=question,
            is_correct=True,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid question choices configuration.",
        ):

            score_quiz(
                contest=contest,
                answers={
                    question.pk: choice.pk,
                },
            )

    def test_question_without_correct_choice_is_rejected(self):

        contest = create_contest()

        question = create_question(
            contest=contest,
        )

        first = create_choice(
            question=question,
            is_correct=False,
        )

        create_choice(
            question=question,
            is_correct=False,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Invalid question choices configuration.",
        ):

            score_quiz(
                contest=contest,
                answers={
                    question.pk: first.pk,
                },
            )


# =========================================================
# SCORING AND PARTICIPATION INTEGRATION
# =========================================================

class ScoringParticipationIntegrationTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = create_user()

        cls.quiz = create_quiz(
            question_count=3,
        )

        cls.contest = cls.quiz["contest"]

        cls.questions = cls.quiz["questions"]

        cls.correct_choices = cls.quiz["correct_choices"]

        cls.answers = {
            question.pk: choice.pk
            for question, choice in zip(
                cls.questions,
                cls.correct_choices,
            )
        }

    def assert_invalid_submission(self, answers):

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            with self.assertRaises(ValidationError):

                submit_quiz_participation(
                    contest_id=self.contest.pk,
                    user=self.user,
                    answers=answers,
                    accepted_rules=True,
                )

        self.assertEqual(
            len(callbacks),
            0,
        )

        self.assertFalse(
            Participation.objects.filter(
                contest=self.contest,
                user=self.user,
            ).exists(),
        )

        self.assertFalse(
            ParticipationAnswer.objects.filter(
                participation__contest=self.contest,
                participation__user=self.user,
            ).exists(),
        )

        self.assertFalse(
            ContestEvent.objects.filter(
                contest=self.contest,
                user=self.user,
                event_type=ContestEvent.EventType.SUBMIT,
            ).exists(),
        )

    def test_missing_answers_do_not_create_participation(self):

        answers = self.answers.copy()

        del answers[self.questions[0].pk]

        self.assert_invalid_submission(answers)

    def test_invalid_choice_does_not_create_participation(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = -1

        self.assert_invalid_submission(answers)

    def test_foreign_question_does_not_create_participation(self):

        another_contest = create_contest()

        question, correct, incorrect = (
            create_question_with_choices(
                contest=another_contest,
            )
        )

        answers = self.answers.copy()

        answers[question.pk] = correct.pk

        self.assert_invalid_submission(answers)

    def test_foreign_choice_does_not_create_participation(self):

        answers = self.answers.copy()

        answers[self.questions[0].pk] = (
            self.correct_choices[1].pk
        )

        self.assert_invalid_submission(answers)

    def test_valid_submission_after_invalid_attempt(self):

        self.assert_invalid_submission({})

        participation = submit_quiz_participation(
            contest_id=self.contest.pk,
            user=self.user,
            answers=self.answers,
            accepted_rules=True,
        )

        self.assertEqual(
            participation.score,
            3,
        )

        self.assertTrue(
            participation.is_eligible,
        )

        self.assertEqual(
            participation.answers.count(),
            3,
        )