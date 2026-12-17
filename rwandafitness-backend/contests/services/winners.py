
from __future__ import annotations

import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import Contest, Winner
from contests.services.notifications import (
    notify_contest_winner,
    notify_contest_prize_delivered,
    notify_contest_winner_disqualified,
)


logger = logging.getLogger(__name__)


# =========================================================
# WINNER STATUS TRANSITIONS
# =========================================================

ALLOWED_STATUS_TRANSITIONS = {
    Winner.Status.SELECTED: {
        Winner.Status.CONTACTED,
        Winner.Status.DISQUALIFIED,
    },
    Winner.Status.CONTACTED: {
        Winner.Status.CONFIRMED,
        Winner.Status.DISQUALIFIED,
    },
    Winner.Status.CONFIRMED: {
        Winner.Status.DELIVERED,
        Winner.Status.DISQUALIFIED,
    },
    Winner.Status.DELIVERED: set(),
    Winner.Status.DISQUALIFIED: set(),
}


PUBLISHABLE_STATUSES = {
    Winner.Status.CONFIRMED,
    Winner.Status.DELIVERED,
}


# =========================================================
# VALIDATE OPERATOR
# =========================================================

def validate_winner_operator(operator) -> None:

    if (
        not operator
        or not operator.is_authenticated
        or not operator.is_active
    ):
        raise ValidationError(
            "An authenticated active operator is required.",
            code="authentication_required",
        )

    if (
        not operator.is_staff
        or not operator.has_perm("contests.change_winner")
    ):
        raise ValidationError(
            "You do not have permission to manage winners.",
            code="permission_denied",
        )


# =========================================================
# LOCK WINNER AND CONTEST
# =========================================================

def get_locked_winner(
    winner_id: int,
) -> Winner:

    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError(
            "Winner locking requires an active transaction."
        )

    try:
        contest_id = (
            Winner.objects
            .values_list(
                "draw__contest_id",
                flat=True,
            )
            .get(pk=winner_id)
        )

    except Winner.DoesNotExist as exc:
        raise ValidationError(
            "Winner not found.",
            code="winner_not_found",
        ) from exc

    # Always lock the contest before the winner.

    try:
        contest = (
            Contest.objects
            .select_for_update()
            .get(pk=contest_id)
        )

    except Contest.DoesNotExist as exc:
        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc

    if contest.status != Contest.Status.COMPLETED:
        raise ValidationError(
            "The contest draw has not been completed.",
            code="contest_not_completed",
        )

    if contest.ends_at > timezone.now():
        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
        )

    try:
        winner = (
            Winner.objects
            .select_for_update()
            .get(
                pk=winner_id,
                draw__contest_id=contest.pk,
            )
        )

    except Winner.DoesNotExist as exc:
        raise ValidationError(
            "Winner not found.",
            code="winner_not_found",
        ) from exc

    return winner


# =========================================================
# VALIDATE WINNER ELIGIBILITY
# =========================================================

def validate_winner_eligibility(
    *,
    winner: Winner,
) -> None:
    """
    Revalidate eligibility before confirming or publishing
    a winner.

    Do not use this validation to prevent disqualification
    or to block the recording of an actual prize delivery.
    """

    participation = winner.participation

    contest_id = winner.draw.contest_id

    if participation.contest_id != contest_id:
        raise ValidationError(
            "The winner participation does not belong "
            "to this contest.",
            code="invalid_winner_participation",
        )

    if winner.prize.contest_id != contest_id:
        raise ValidationError(
            "The winner prize does not belong "
            "to this contest.",
            code="invalid_winner_prize",
        )

    if not participation.is_eligible:
        raise ValidationError(
            "The participant is no longer eligible.",
            code="participant_not_eligible",
        )

    if not participation.accepted_rules:
        raise ValidationError(
            "The participant has not accepted the rules.",
            code="rules_not_accepted",
        )

    if not participation.user.is_active:
        raise ValidationError(
            "The participant account is inactive.",
            code="inactive_participant",
        )


# =========================================================
# WINNER TIMESTAMP VALIDATION
# =========================================================

def validate_winner_publication_timestamp(
    *,
    winner: Winner,
) -> None:
    """
    A published winner must have a publication timestamp
    between the contest end and the current time.
    """

    contest = winner.draw.contest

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
            "Invalid winner publication timestamp.",
            code="invalid_publication_timestamp",
        )


def validate_winner_delivery_timestamp(
    *,
    winner: Winner,
) -> None:
    """
    A delivered prize must have a delivery timestamp
    between the contest end and the current time.

    Delivery before official winner publication is allowed.
    """

    contest = winner.draw.contest

    if (
        winner.status != Winner.Status.DELIVERED
        or winner.delivered_at is None
        or not (
            contest.ends_at
            <= winner.delivered_at
            <= timezone.now()
        )
    ):
        raise ValidationError(
            "Invalid prize delivery timestamp.",
            code="invalid_delivery_timestamp",
        )


# =========================================================
# RESULTS FINALIZATION PROTECTION
# =========================================================

def validate_results_not_finalized(
    *,
    winner: Winner,
) -> None:

    contest = winner.draw.contest

    if contest.results_finalized_at is not None:
        raise ValidationError(
            "The official contest results have been "
            "finalized and can no longer be modified.",
            code="results_already_finalized",
        )


def validate_finalized_winner_transition(
    *,
    winner: Winner,
    new_status: str,
) -> None:

    contest = winner.draw.contest

    if contest.results_finalized_at is None:
        return

    # Allow idempotent operations.

    if winner.status == new_status:
        return

    # Prize delivery remains possible after finalization.

    if (
        winner.status == Winner.Status.CONFIRMED
        and new_status == Winner.Status.DELIVERED
    ):
        try:
            validate_winner_publication_timestamp(
                winner=winner,
            )
        except ValidationError as exc:
            raise ValidationError(
                "Prize delivery after finalization requires "
                "a valid winner publication.",
                code="results_already_finalized",
            ) from exc

        return

    raise ValidationError(
        "Winner status cannot be modified after "
        "the official results have been finalized, "
        "except for prize delivery.",
        code="results_already_finalized",
    )


# =========================================================
# APPEND WINNER AUDIT NOTE
# =========================================================

def append_winner_audit_note(
    *,
    winner: Winner,
    operator,
    action: str,
    reason: str = "",
) -> None:

    timestamp = timezone.now().isoformat()

    entry = (
        f"[{timestamp}] "
        f"Operator ID: {operator.pk} | "
        f"Action: {action}"
    )

    reason = (reason or "").strip()

    if reason:
        entry += f" | Reason: {reason}"

    existing_notes = (winner.notes or "").strip()

    winner.notes = "\n".join(
        part
        for part in (
            existing_notes,
            entry,
        )
        if part
    )


# =========================================================
# WINNER PUBLICATION NOTIFICATION
# =========================================================

def send_winner_publication_notification(
    *,
    winner_id: int,
) -> None:

    try:

        with transaction.atomic():

            winner = get_locked_winner(
                winner_id,
            )

            if (
                winner.status not in PUBLISHABLE_STATUSES
                or not winner.is_published
            ):
                return

            validate_winner_publication_timestamp(
                winner=winner,
            )

            if winner.status == Winner.Status.DELIVERED:

                validate_winner_delivery_timestamp(
                    winner=winner,
                )

            validate_winner_eligibility(
                winner=winner,
            )

            notify_contest_winner(
                winner=winner,
            )

    except Exception:

        logger.exception(
            "Failed to create publication notification "
            "for winner ID %s.",
            winner_id,
        )


# =========================================================
# PRIZE DELIVERY NOTIFICATION
# =========================================================

def send_prize_delivery_notification(
    *,
    winner_id: int,
) -> None:

    try:

        with transaction.atomic():

            winner = get_locked_winner(
                winner_id,
            )

            if (
                winner.status != Winner.Status.DELIVERED
                or not winner.is_published
            ):
                return

            validate_winner_publication_timestamp(
                winner=winner,
            )

            validate_winner_delivery_timestamp(
                winner=winner,
            )

            notify_contest_prize_delivered(
                winner=winner,
            )

    except Exception:

        logger.exception(
            "Failed to create prize delivery notification "
            "for winner ID %s.",
            winner_id,
        )


# =========================================================
# WINNER DISQUALIFICATION NOTIFICATION
# =========================================================

def send_winner_disqualification_notification(
    *,
    winner_id: int,
) -> None:
    """
    Reconcile a missing disqualification notification.

    This helper can be called by background reconciliation
    tasks, including after a user account is reactivated.

    The primary disqualification operation creates the
    corrective notification inside its own transaction.
    """

    try:

        with transaction.atomic():

            winner = get_locked_winner(
                winner_id,
            )

            if winner.status != Winner.Status.DISQUALIFIED:
                return

            notify_contest_winner_disqualified(
                winner=winner,
            )

    except Exception:

        logger.exception(
            "Failed to create disqualification notification "
            "for winner ID %s.",
            winner_id,
        )


# =========================================================
# SCHEDULE PUBLICATION NOTIFICATIONS
# =========================================================

def schedule_winner_publication_notifications(
    *,
    winner: Winner,
) -> None:

    transaction.on_commit(
        lambda winner_id=winner.pk: (
            send_winner_publication_notification(
                winner_id=winner_id,
            )
        )
    )

    # If the prize was delivered before publication,
    # create its notification after official publication.

    if winner.status == Winner.Status.DELIVERED:

        transaction.on_commit(
            lambda winner_id=winner.pk: (
                send_prize_delivery_notification(
                    winner_id=winner_id,
                )
            )
        )


# =========================================================
# VALIDATE STATUS TRANSITION
# =========================================================

def validate_winner_status_transition(
    *,
    winner: Winner,
    new_status: str,
) -> None:

    if new_status not in Winner.Status.values:
        raise ValidationError(
            "Invalid winner status.",
            code="invalid_winner_status",
        )

    if winner.status == new_status:
        return

    allowed_statuses = (
        ALLOWED_STATUS_TRANSITIONS.get(
            winner.status,
            set(),
        )
    )

    if new_status not in allowed_statuses:
        raise ValidationError(
            "Invalid winner status transition: "
            f"{winner.status} -> {new_status}.",
            code="invalid_status_transition",
        )


# =========================================================
# UPDATE WINNER STATUS
# =========================================================

@transaction.atomic
def update_winner_status(
    *,
    winner_id: int,
    new_status: str,
    operator,
    reason: str = "",
) -> Winner:

    validate_winner_operator(
        operator,
    )

    winner = get_locked_winner(
        winner_id,
    )

    validate_winner_status_transition(
        winner=winner,
        new_status=new_status,
    )

    # -----------------------------------------------------
    # PROTECT FINALIZED RESULTS
    # -----------------------------------------------------

    validate_finalized_winner_transition(
        winner=winner,
        new_status=new_status,
    )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    if winner.status == new_status:

        if new_status == Winner.Status.DELIVERED:

            validate_winner_delivery_timestamp(
                winner=winner,
            )

            if winner.is_published:

                validate_winner_publication_timestamp(
                    winner=winner,
                )

        if (
            new_status == Winner.Status.DELIVERED
            and winner.is_published
        ):

            transaction.on_commit(
                lambda winner_id=winner.pk: (
                    send_prize_delivery_notification(
                        winner_id=winner_id,
                    )
                )
            )

        elif new_status == Winner.Status.DISQUALIFIED:

            # Repair a missing corrective notification
            # without changing the winner status or audit.

            notify_contest_winner_disqualified(
                winner=winner,
            )

        return winner

    # -----------------------------------------------------
    # REVALIDATE ELIGIBILITY BEFORE CONFIRMATION
    # -----------------------------------------------------

    if new_status == Winner.Status.CONFIRMED:

        validate_winner_eligibility(
            winner=winner,
        )

    # -----------------------------------------------------
    # VALIDATE REASON
    # -----------------------------------------------------

    reason = (reason or "").strip()

    if len(reason) > 2000:
        raise ValidationError(
            "The reason cannot exceed 2000 characters.",
            code="invalid_winner_reason",
        )

    if (
        new_status == Winner.Status.DISQUALIFIED
        and not reason
    ):
        raise ValidationError(
            "A disqualification reason is required.",
            code="disqualification_reason_required",
        )

    # -----------------------------------------------------
    # UPDATE STATUS
    # -----------------------------------------------------

    previous_status = winner.status

    winner.status = new_status

    update_fields = {
        "status",
        "notes",
        "updated_at",
    }

    # -----------------------------------------------------
    # PRIZE DELIVERY
    # -----------------------------------------------------

    if new_status == Winner.Status.DELIVERED:

        if winner.is_published:

            validate_winner_publication_timestamp(
                winner=winner,
            )

        winner.delivered_at = timezone.now()

        validate_winner_delivery_timestamp(
            winner=winner,
        )

        update_fields.add(
            "delivered_at",
        )

    # -----------------------------------------------------
    # DISQUALIFICATION
    # -----------------------------------------------------

    if new_status == Winner.Status.DISQUALIFIED:

        winner.is_published = False

        winner.published_at = None

        update_fields.update({
            "is_published",
            "published_at",
        })

    # -----------------------------------------------------
    # AUDIT
    # -----------------------------------------------------

    append_winner_audit_note(
        winner=winner,
        operator=operator,
        action=(
            f"STATUS_CHANGED: "
            f"{previous_status} -> {new_status}"
        ),
        reason=reason,
    )

    winner.save(
        update_fields=sorted(
            update_fields,
        ),
    )

    # -----------------------------------------------------
    # CREATE CORRECTIVE NOTIFICATION
    # -----------------------------------------------------

    if new_status == Winner.Status.DISQUALIFIED:

        # Keep the status change and corrective
        # notification in the same transaction.
        #
        # The notification service checks whether
        # the original winner notification exists.
        #
        # Do not catch exceptions here:
        # a notification creation failure must roll
        # back the disqualification transaction.

        notify_contest_winner_disqualified(
            winner=winner,
        )

    # -----------------------------------------------------
    # SCHEDULE PRIZE DELIVERY NOTIFICATION
    # -----------------------------------------------------

    if (
        new_status == Winner.Status.DELIVERED
        and winner.is_published
    ):

        transaction.on_commit(
            lambda winner_id=winner.pk: (
                send_prize_delivery_notification(
                    winner_id=winner_id,
                )
            )
        )

    return winner


# =========================================================
# MARK WINNER AS CONTACTED
# =========================================================

def mark_winner_contacted(
    *,
    winner_id: int,
    operator,
    reason: str = "",
) -> Winner:

    return update_winner_status(
        winner_id=winner_id,
        new_status=Winner.Status.CONTACTED,
        operator=operator,
        reason=reason,
    )


# =========================================================
# CONFIRM WINNER
# =========================================================

def confirm_winner(
    *,
    winner_id: int,
    operator,
    reason: str = "",
) -> Winner:

    return update_winner_status(
        winner_id=winner_id,
        new_status=Winner.Status.CONFIRMED,
        operator=operator,
        reason=reason,
    )


# =========================================================
# MARK PRIZE AS DELIVERED
# =========================================================

def mark_winner_delivered(
    *,
    winner_id: int,
    operator,
    reason: str = "",
) -> Winner:

    return update_winner_status(
        winner_id=winner_id,
        new_status=Winner.Status.DELIVERED,
        operator=operator,
        reason=reason,
    )


# =========================================================
# DISQUALIFY WINNER
# =========================================================

def disqualify_winner(
    *,
    winner_id: int,
    operator,
    reason: str,
) -> Winner:

    return update_winner_status(
        winner_id=winner_id,
        new_status=Winner.Status.DISQUALIFIED,
        operator=operator,
        reason=reason,
    )


# =========================================================
# PUBLISH WINNER
# =========================================================

@transaction.atomic
def publish_winner(
    *,
    winner_id: int,
    operator,
) -> Winner:

    validate_winner_operator(
        operator,
    )

    winner = get_locked_winner(
        winner_id,
    )

    if winner.status not in PUBLISHABLE_STATUSES:
        raise ValidationError(
            "Only confirmed or delivered winners "
            "can be published.",
            code="winner_not_publishable",
        )

    # -----------------------------------------------------
    # VALIDATE EXISTING DELIVERY TIMESTAMP
    # -----------------------------------------------------

    if winner.status == Winner.Status.DELIVERED:

        validate_winner_delivery_timestamp(
            winner=winner,
        )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    if winner.is_published:

        validate_winner_publication_timestamp(
            winner=winner,
        )

        schedule_winner_publication_notifications(
            winner=winner,
        )

        return winner

    # -----------------------------------------------------
    # PROTECT FINALIZED RESULTS
    # -----------------------------------------------------

    validate_results_not_finalized(
        winner=winner,
    )

    # -----------------------------------------------------
    # REVALIDATE WINNER ELIGIBILITY
    # -----------------------------------------------------

    validate_winner_eligibility(
        winner=winner,
    )

    # -----------------------------------------------------
    # PUBLISH WINNER
    # -----------------------------------------------------

    winner.is_published = True

    winner.published_at = timezone.now()

    validate_winner_publication_timestamp(
        winner=winner,
    )

    append_winner_audit_note(
        winner=winner,
        operator=operator,
        action="WINNER_PUBLISHED",
    )

    winner.save(
        update_fields=[
            "is_published",
            "published_at",
            "notes",
            "updated_at",
        ],
    )

    # -----------------------------------------------------
    # SCHEDULE WINNER NOTIFICATIONS
    # -----------------------------------------------------

    schedule_winner_publication_notifications(
        winner=winner,
    )

    return winner


# =========================================================
# UNPUBLISH WINNER
# =========================================================

@transaction.atomic
def unpublish_winner(
    *,
    winner_id: int,
    operator,
    reason: str,
) -> Winner:

    validate_winner_operator(
        operator,
    )

    winner = get_locked_winner(
        winner_id,
    )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    if not winner.is_published:
        return winner

    # -----------------------------------------------------
    # PROTECT FINALIZED RESULTS
    # -----------------------------------------------------

    validate_results_not_finalized(
        winner=winner,
    )

    # -----------------------------------------------------
    # VALIDATE REASON
    # -----------------------------------------------------

    reason = (reason or "").strip()

    if not reason:
        raise ValidationError(
            "An unpublication reason is required.",
            code="unpublication_reason_required",
        )

    if len(reason) > 2000:
        raise ValidationError(
            "The reason cannot exceed 2000 characters.",
            code="invalid_winner_reason",
        )

    # -----------------------------------------------------
    # UNPUBLISH WINNER
    # -----------------------------------------------------

    winner.is_published = False

    winner.published_at = None

    append_winner_audit_note(
        winner=winner,
        operator=operator,
        action="WINNER_UNPUBLISHED",
        reason=reason,
    )

    winner.save(
        update_fields=[
            "is_published",
            "published_at",
            "notes",
            "updated_at",
        ],
    )

    return winner
