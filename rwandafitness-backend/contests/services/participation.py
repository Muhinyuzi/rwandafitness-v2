import logging

from typing import Mapping

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from contests.models import (
    Contest,
    Participation,
    ParticipationAnswer,
)

from contests.services.scoring import score_quiz

from contests.services.events import (
    register_submission_event,
)

from contests.services.notifications import (
    notify_contest_participation,
)


logger = logging.getLogger(__name__)


# =========================================================
# PARTICIPATION VALIDATION
# =========================================================

def validate_participation(
    contest: Contest,
    user,
    accepted_rules: bool,
) -> None:

    if not user or not user.is_authenticated:

        raise ValidationError(
            "Authentication is required.",
            code="authentication_required",
        )

    if not user.is_active:

        raise ValidationError(
            "This user account is inactive.",
            code="inactive_account",
        )

    if contest.contest_type != Contest.ContestType.QUIZ:

        raise ValidationError(
            "Only quiz contests are supported.",
            code="unsupported_contest_type",
        )

    if contest.status != Contest.Status.PUBLISHED:

        raise ValidationError(
            "This contest is not available.",
            code="contest_unavailable",
        )

    now = timezone.now()

    if now < contest.starts_at:

        raise ValidationError(
            "This contest has not started yet.",
            code="contest_not_started",
        )

    if now >= contest.ends_at:

        raise ValidationError(
            "This contest has ended.",
            code="contest_ended",
        )

    if accepted_rules is not True:

        raise ValidationError(
            "You must accept the contest rules.",
            code="rules_not_accepted",
        )

    already_participated = Participation.objects.filter(
        contest=contest,
        user=user,
    ).exists()

    if already_participated:

        raise ValidationError(
            "You have already participated in this contest.",
            code="already_participated",
        )


# =========================================================
# PARTICIPATION NOTIFICATION
# =========================================================

def send_participation_notification(
    *,
    participation_id: int,
) -> None:

    try:

        participation = (
            Participation.objects
            .select_related(
                "contest",
                "user",
            )
            .get(
                pk=participation_id,
            )
        )

        notify_contest_participation(
            participation=participation,
        )

    except Exception:

        logger.exception(
            "Failed to create contest participation "
            "notification for participation ID %s.",
            participation_id,
        )


# =========================================================
# SUBMIT QUIZ PARTICIPATION
# =========================================================

@transaction.atomic
def submit_quiz_participation(
    *,
    contest_id: int,
    user,
    answers: Mapping[int, int],
    accepted_rules: bool,
) -> Participation:

    # -----------------------------------------------------
    # LOCK CONTEST
    # -----------------------------------------------------

    try:

        contest = Contest.objects.select_for_update().get(
            pk=contest_id,
        )

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )

    # -----------------------------------------------------
    # VALIDATE PARTICIPATION
    # -----------------------------------------------------

    validate_participation(
        contest=contest,
        user=user,
        accepted_rules=accepted_rules,
    )

    # -----------------------------------------------------
    # CALCULATE SCORE
    # -----------------------------------------------------

    result = score_quiz(
        contest=contest,
        answers=answers,
    )

    # -----------------------------------------------------
    # CREATE PARTICIPATION
    # -----------------------------------------------------

    try:

        with transaction.atomic():

            participation = Participation.objects.create(
                contest=contest,
                user=user,
                score=result.score,
                maximum_score=result.maximum_score,
                score_percentage=result.score_percentage,
                is_eligible=result.is_eligible,
                accepted_rules=True,
            )

    except IntegrityError:

        if Participation.objects.filter(
            contest=contest,
            user=user,
        ).exists():

            raise ValidationError(
                "You have already participated in this contest.",
                code="already_participated",
            )

        raise

    # -----------------------------------------------------
    # SAVE PARTICIPATION ANSWERS
    # -----------------------------------------------------

    participation_answers = [

        ParticipationAnswer(
            participation=participation,
            question_id=answer.question_id,
            selected_choice_id=answer.selected_choice_id,
            is_correct=answer.is_correct,
            points_awarded=answer.points_awarded,
        )

        for answer in result.answers
    ]

    ParticipationAnswer.objects.bulk_create(
        participation_answers,
    )

    # -----------------------------------------------------
    # REGISTER TRUSTED SUBMISSION EVENT
    # -----------------------------------------------------

    register_submission_event(
        participation=participation,
    )

    # -----------------------------------------------------
    # SCHEDULE PARTICIPATION NOTIFICATION
    # -----------------------------------------------------

    transaction.on_commit(
        lambda participation_id=participation.pk: (
            send_participation_notification(
                participation_id=participation_id,
            )
        )
    )

    # -----------------------------------------------------
    # RETURN PARTICIPATION
    # -----------------------------------------------------

    return participation