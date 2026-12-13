from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Mapping

from django.core.exceptions import ValidationError

from contests.models import Contest


# =========================================================
# SCORING RESULT
# =========================================================

@dataclass(frozen=True)
class ScoredAnswer:

    question_id: int
    selected_choice_id: int
    is_correct: bool
    points_awarded: int


@dataclass(frozen=True)
class QuizScoreResult:

    score: int
    maximum_score: int
    score_percentage: Decimal
    is_eligible: bool

    correct_answers_count: int
    total_questions_count: int

    answers: tuple[ScoredAnswer, ...]


# =========================================================
# SCORE PERCENTAGE
# =========================================================

def calculate_score_percentage(
    score: int,
    maximum_score: int,
) -> Decimal:

    if maximum_score <= 0:

        raise ValidationError(
            "Maximum score must be greater than zero."
        )

    if score < 0 or score > maximum_score:

        raise ValidationError(
            "Invalid score."
        )

    percentage = (
        Decimal(score)
        * Decimal("100")
        / Decimal(maximum_score)
    )

    return percentage.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# =========================================================
# QUIZ SCORING
# =========================================================

def score_quiz(
    contest: Contest,
    answers: Mapping[int, int],
) -> QuizScoreResult:

    # -----------------------------------------------------
    # CONTEST TYPE
    # -----------------------------------------------------

    if contest.contest_type != Contest.ContestType.QUIZ:

        raise ValidationError(
            "Only quiz contests can be scored."
        )

    if not 0 <= contest.minimum_score_percentage <= 100:

        raise ValidationError(
            "Invalid minimum score percentage."
        )

    # -----------------------------------------------------
    # LOAD QUESTIONS AND CHOICES
    # -----------------------------------------------------

    questions = list(
        contest.questions.prefetch_related(
            "choices",
        )
    )

    if not questions:

        raise ValidationError(
            "This contest has no questions."
        )

    expected_question_ids = {
        question.pk
        for question in questions
    }

    submitted_question_ids = set(
        answers.keys()
    )

    # -----------------------------------------------------
    # VALIDATE SUBMITTED QUESTIONS
    # -----------------------------------------------------

    unknown_question_ids = (
        submitted_question_ids
        - expected_question_ids
    )

    missing_question_ids = (
        expected_question_ids
        - submitted_question_ids
    )

    errors = []

    if unknown_question_ids:

        errors.append(
            "One or more submitted questions "
            "do not belong to this contest."
        )

    if missing_question_ids:

        errors.append(
            "All contest questions must be answered."
        )

    if errors:

        raise ValidationError(errors)

    # -----------------------------------------------------
    # INITIALIZE SCORING
    # -----------------------------------------------------

    score = 0
    maximum_score = 0
    correct_answers_count = 0

    scored_answers = []

    # -----------------------------------------------------
    # SCORE EACH QUESTION
    # -----------------------------------------------------

    for question in questions:

        if question.points <= 0:

            raise ValidationError(
                "Invalid question scoring configuration."
            )

        choices = {
            choice.pk: choice
            for choice in question.choices.all()
        }

        correct_choices_count = sum(
            1
            for choice in choices.values()
            if choice.is_correct
        )

        if (
            len(choices) < 2
            or correct_choices_count != 1
        ):

            raise ValidationError(
                "Invalid question choices configuration."
            )

        selected_choice_id = answers[question.pk]

        selected_choice = choices.get(
            selected_choice_id
        )

        if selected_choice is None:

            raise ValidationError(
                f"Invalid choice for question "
                f"{question.pk}."
            )

        is_correct = selected_choice.is_correct

        points_awarded = (
            question.points
            if is_correct
            else 0
        )

        maximum_score += question.points
        score += points_awarded

        if is_correct:

            correct_answers_count += 1

        scored_answers.append(
            ScoredAnswer(
                question_id=question.pk,
                selected_choice_id=selected_choice.pk,
                is_correct=is_correct,
                points_awarded=points_awarded,
            )
        )

    # -----------------------------------------------------
    # CALCULATE PERCENTAGE
    # -----------------------------------------------------

    score_percentage = calculate_score_percentage(
        score=score,
        maximum_score=maximum_score,
    )

    # -----------------------------------------------------
    # DETERMINE SCORE ELIGIBILITY
    # -----------------------------------------------------

    is_eligible = (
        score * 100
        >= (
            maximum_score
            * contest.minimum_score_percentage
        )
    )

    # -----------------------------------------------------
    # RETURN RESULT
    # -----------------------------------------------------

    return QuizScoreResult(
        score=score,
        maximum_score=maximum_score,
        score_percentage=score_percentage,
        is_eligible=is_eligible,
        correct_answers_count=correct_answers_count,
        total_questions_count=len(questions),
        answers=tuple(scored_answers),
    )