
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.utils import timezone

from notifications.models import Notification
from notifications.services import create_notification

from contests.models import (
    Contest,
    Participation,
    Winner,
)


# =========================================================
# CONSTANTS
# =========================================================

MY_PARTICIPATIONS_LINK = "/my-participations"

PUBLISHED_WINNER_STATUSES = frozenset({
    Winner.Status.CONFIRMED,
    Winner.Status.DELIVERED,
})


# =========================================================
# HELPERS
# =========================================================

def get_contest_link(contest: Contest) -> str:

    return f"/contests/{contest.slug}"


def get_contest_winners_link(contest: Contest) -> str:

    return f"/contests/{contest.slug}/winners"


def validate_saved_instance(instance) -> None:

    if (
        instance is None
        or not instance.pk
        or instance._state.adding
    ):

        raise ValidationError(
            "A saved model instance is required.",
            code="invalid_instance",
        )


def validate_contest_ended(contest: Contest) -> None:

    if timezone.now() < contest.ends_at:

        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
        )


def validate_participation(
    participation: Participation,
) -> None:

    validate_saved_instance(participation)

    if not participation.accepted_rules:

        raise ValidationError(
            "The contest rules were not accepted.",
            code="rules_not_accepted",
        )


# =========================================================
# VALIDATE WINNER
# =========================================================

def validate_winner(winner: Winner) -> None:

    validate_saved_instance(winner)

    validate_participation(
        winner.participation,
    )

    contest = winner.draw.contest

    if (
        winner.participation.contest_id != contest.pk
        or winner.prize.contest_id != contest.pk
    ):

        raise ValidationError(
            "The winner records are inconsistent.",
            code="invalid_winner_contest",
        )

    if not winner.participation.is_eligible:

        raise ValidationError(
            "The winner is not eligible.",
            code="winner_not_eligible",
        )

    if contest.status != Contest.Status.COMPLETED:

        raise ValidationError(
            "The contest draw has not been completed.",
            code="contest_not_completed",
        )

    validate_contest_ended(contest)


# =========================================================
# VALIDATE PRIZE DELIVERY TIMESTAMP
# =========================================================

def validate_prize_delivery_date(
    winner: Winner,
) -> None:

    contest = winner.draw.contest

    if winner.status != Winner.Status.DELIVERED:

        raise ValidationError(
            "The prize has not been delivered.",
            code="prize_not_delivered",
        )

    if (
        winner.delivered_at is None
        or not (
            contest.ends_at
            <= winner.delivered_at
            <= timezone.now()
        )
    ):

        raise ValidationError(
            "The prize delivery date is invalid.",
            code="invalid_delivery_date",
        )


# =========================================================
# VALIDATE PUBLISHED WINNER
# =========================================================

def validate_published_winner(
    winner: Winner,
) -> None:

    validate_winner(winner)

    contest = winner.draw.contest

    if winner.status not in PUBLISHED_WINNER_STATUSES:

        raise ValidationError(
            "The winner has not been confirmed.",
            code="winner_not_confirmed",
        )

    if (
        not winner.is_published
        or winner.published_at is None
        or not (
            contest.ends_at
            <= winner.published_at
            <= timezone.now()
        )
    ):

        raise ValidationError(
            "The winner has not been officially published.",
            code="winner_not_published",
        )

    # A delivered winner must also have a valid
    # delivery timestamp before any notification.

    if winner.status == Winner.Status.DELIVERED:

        validate_prize_delivery_date(winner)


# =========================================================
# VALIDATE FINALIZED RESULTS
# =========================================================

def validate_finalized_results(
    contest: Contest,
) -> None:

    validate_saved_instance(contest)

    validate_contest_ended(contest)

    if contest.status != Contest.Status.COMPLETED:

        raise ValidationError(
            "The contest draw has not been completed.",
            code="contest_not_completed",
        )

    if (
        contest.results_finalized_at is None
        or not (
            contest.ends_at
            <= contest.results_finalized_at
            <= timezone.now()
        )
    ):

        raise ValidationError(
            "The official contest results "
            "have not been finalized.",
            code="results_not_finalized",
        )


# =========================================================
# NOTIFY PARTICIPATION
# =========================================================

def notify_contest_participation(
    *,
    participation: Participation,
):

    validate_participation(participation)

    contest = participation.contest

    user = participation.user

    if not user.is_active:

        return None, False

    return create_notification(

        user=user,

        notification_type="contest_participation",

        title="Participation successful!",

        message=(
            f"Your participation in "
            f'"{contest.title}" '
            f"has been successfully submitted. "
            f"Thank you for participating!"
        ),

        link=MY_PARTICIPATIONS_LINK,

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"participation:{participation.pk}"
        ),
    )


# =========================================================
# NOTIFY CONTEST CLOSED
# =========================================================

def notify_contest_closed(
    *,
    participation: Participation,
):

    validate_participation(participation)

    contest = participation.contest

    user = participation.user

    validate_contest_ended(contest)

    if contest.status not in (
        Contest.Status.CLOSED,
        Contest.Status.COMPLETED,
    ):

        raise ValidationError(
            "The contest has not been closed.",
            code="contest_not_closed",
        )

    if not user.is_active:

        return None, False

    return create_notification(

        user=user,

        notification_type="contest_closed",

        title="The contest has ended",

        message=(
            f'"{contest.title}" has ended. '
            f"You can now check your participation "
            f"score in your account."
        ),

        link=MY_PARTICIPATIONS_LINK,

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"closed:user:{user.pk}"
        ),
    )


# =========================================================
# NOTIFY PUBLISHED WINNER
# =========================================================

def notify_contest_winner(
    *,
    winner: Winner,
):

    validate_published_winner(winner)

    contest = winner.draw.contest

    user = winner.participation.user

    if not user.is_active:

        return None, False

    return create_notification(

        user=user,

        notification_type="contest_winner",

        title="Congratulations! You won!",

        message=(
            f'You have won "{winner.prize.name}" '
            f'in the contest "{contest.title}". '
            f"Thank you for being part of "
            f"the RwandaFitness community!"
        ),

        link=MY_PARTICIPATIONS_LINK,

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"winner:{winner.pk}:published"
        ),
    )


# =========================================================
# NOTIFY OFFICIAL CONTEST RESULTS
# =========================================================

def notify_contest_results(
    *,
    participation: Participation,
):

    validate_participation(participation)

    contest = participation.contest

    user = participation.user

    validate_finalized_results(contest)

    if not user.is_active:

        return None, False

    return create_notification(

        user=user,

        notification_type="contest_results",

        title="Contest results are available",

        message=(
            f'The official results of "{contest.title}" '
            f"are now available. "
            f"Thank you for participating!"
        ),

        link=get_contest_winners_link(contest),

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"results:user:{user.pk}"
        ),
    )


# =========================================================
# NOTIFY PRIZE DELIVERY
# =========================================================

def notify_contest_prize_delivered(
    *,
    winner: Winner,
):

    # Never reveal a winner before official publication,
    # even if the prize has already been delivered.

    validate_published_winner(winner)

    validate_prize_delivery_date(winner)

    contest = winner.draw.contest

    user = winner.participation.user

    if not user.is_active:

        return None, False

    return create_notification(

        user=user,

        notification_type="contest_prize_delivered",

        title="Your prize has been delivered!",

        message=(
            f'Your prize "{winner.prize.name}" '
            f'from "{contest.title}" '
            f"has been marked as delivered. "
            f"Thank you for participating "
            f"in RwandaFitness contests!"
        ),

        link=MY_PARTICIPATIONS_LINK,

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"winner:{winner.pk}:delivered"
        ),
    )


# =========================================================
# NOTIFY WINNER DISQUALIFICATION
# =========================================================

def notify_contest_winner_disqualified(
    *,
    winner: Winner,
) -> tuple[Notification | None, bool]:
    """
    Notify a previously notified winner that their
    winner status has changed.

    The original winner notification and its
    deduplication key are preserved.

    Eligibility and rules acceptance are intentionally
    not required because their loss may be the reason
    for disqualification.
    """

    validate_saved_instance(winner)

    participation = winner.participation

    validate_saved_instance(participation)

    contest = winner.draw.contest

    user = participation.user

    # -----------------------------------------------------
    # VALIDATE CONTEST CONSISTENCY
    # -----------------------------------------------------

    if (
        participation.contest_id != contest.pk
        or winner.prize.contest_id != contest.pk
    ):

        raise ValidationError(
            "The winner records are inconsistent.",
            code="invalid_winner_contest",
        )

    if contest.status != Contest.Status.COMPLETED:

        raise ValidationError(
            "The contest draw has not been completed.",
            code="contest_not_completed",
        )

    validate_contest_ended(contest)

    # -----------------------------------------------------
    # VALIDATE DISQUALIFICATION
    # -----------------------------------------------------

    if winner.status != Winner.Status.DISQUALIFIED:

        raise ValidationError(
            "The winner has not been disqualified.",
            code="winner_not_disqualified",
        )

    if (
        winner.is_published
        or winner.published_at is not None
    ):

        raise ValidationError(
            "The disqualified winner is still published.",
            code="winner_still_published",
        )

    if winner.delivered_at is not None:

        raise ValidationError(
            "A delivered prize cannot be disqualified.",
            code="prize_already_delivered",
        )

    # -----------------------------------------------------
    # VALIDATE RECIPIENT
    # -----------------------------------------------------

    if not user.is_active:

        return None, False

    # -----------------------------------------------------
    # CHECK ORIGINAL WINNER NOTIFICATION
    # -----------------------------------------------------

    original_notification_key = (
        f"contest:{contest.pk}:"
        f"winner:{winner.pk}:published"
    )

    original_notification_exists = (
        Notification.objects.filter(
            user_id=user.pk,
            notification_type="contest_winner",
            deduplication_key=original_notification_key,
        ).exists()
    )

    if not original_notification_exists:

        return None, False

    # -----------------------------------------------------
    # CREATE CORRECTIVE NOTIFICATION
    # -----------------------------------------------------

    return create_notification(

        user=user,

        notification_type="contest_winner_disqualified",

        title="Contest winner status updated",

        message=(
            f'Your winner status for "{contest.title}" '
            f"has changed. "
            f"Please check your participation details "
            f"or contact RwandaFitness for more information."
        ),

        link=MY_PARTICIPATIONS_LINK,

        deduplication_key=(
            f"contest:{contest.pk}:"
            f"winner:{winner.pk}:disqualified"
        ),
    )

# =========================================================
# CONTEST CANCELLATION NOTIFICATION
# =========================================================

def notify_contest_canceled(
    *,
    participation: Participation,
) -> tuple[Notification | None, bool]:

    validate_participation(participation)

    contest = participation.contest
    user = participation.user

    if contest.status != Contest.Status.CANCELED:

        raise ValidationError(
            "The contest has not been canceled.",
            code="contest_not_canceled",
        )

    if not user.is_active:
        return None, False

    return create_notification(
        user=user,
        notification_type="contest_canceled",
        title="Contest canceled",
        message=(
            f'The contest "{contest.title}" has been canceled. '
            "We apologize for any inconvenience and "
            "thank you for your understanding."
        ),
        link=MY_PARTICIPATIONS_LINK,
        deduplication_key=(
            f"contest:{contest.pk}:"
            f"canceled:user:{user.pk}"
        ),
    )
