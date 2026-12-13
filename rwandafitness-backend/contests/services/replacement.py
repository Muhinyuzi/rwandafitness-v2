from __future__ import annotations

import secrets

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import (
    Contest,
    ContestDraw,
    Participation,
    Prize,
    Winner,
)


# =========================================================
# REPLACEMENT CONFIGURATION
# =========================================================

REPLACEMENT_ALGORITHM = "system_random_choice_v1"


# =========================================================
# OPERATOR VALIDATION
# =========================================================

def validate_replacement_operator(operator) -> None:

    if (
        not operator
        or not operator.is_authenticated
        or not operator.is_active
    ):

        raise ValidationError(
            "An authenticated active operator is required.",
            code="authentication_required",
        )

    required_permissions = (
        "contests.change_contest",
        "contests.change_contestdraw",
        "contests.change_winner",
        "contests.add_winner",
    )

    if (
        not operator.is_staff
        or not operator.has_perms(required_permissions)
    ):

        raise ValidationError(
            "You do not have permission to perform "
            "a replacement draw.",
            code="permission_denied",
        )


# =========================================================
# LOCK CONTEST
# =========================================================

def get_locked_replacement_contest(
    winner_id: int,
) -> Contest:

    try:

        contest_id = (
            Winner.objects
            .values_list(
                "draw__contest_id",
                flat=True,
            )
            .get(pk=winner_id)
        )

    except Winner.DoesNotExist:

        raise ValidationError(
            "Winner not found.",
            code="winner_not_found",
        )

    try:

        return (
            Contest.objects
            .select_for_update()
            .get(pk=contest_id)
        )

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )


# =========================================================
# VALIDATE CONTEST
# =========================================================

def validate_contest_for_replacement(
    contest: Contest,
) -> None:

    if contest.status != Contest.Status.COMPLETED:

        raise ValidationError(
            "Only completed contests allow "
            "replacement draws.",
            code="contest_not_completed",
        )

    if timezone.now() < contest.ends_at:

        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
        )

    # -----------------------------------------------------
    # PROTECT FINALIZED RESULTS
    # -----------------------------------------------------

    if contest.results_finalized_at is not None:

        raise ValidationError(
            "Replacement draws are not allowed after "
            "the official contest results have been finalized.",
            code="results_already_finalized",
        )


# =========================================================
# LOCK DISQUALIFIED WINNER
# =========================================================

def get_locked_disqualified_winner(
    *,
    winner_id: int,
    contest: Contest,
) -> Winner:

    try:

        winner = (
            Winner.objects
            .select_for_update()
            .get(
                pk=winner_id,
                draw__contest_id=contest.pk,
            )
        )

    except Winner.DoesNotExist:

        raise ValidationError(
            "Winner not found.",
            code="winner_not_found",
        )

    if winner.status != Winner.Status.DISQUALIFIED:

        raise ValidationError(
            "Only disqualified winners can be replaced.",
            code="winner_not_disqualified",
        )

    if winner.is_published or winner.published_at:

        raise ValidationError(
            "The disqualified winner must not be published.",
            code="winner_still_published",
        )

    if winner.delivered_at is not None:

        raise ValidationError(
            "A delivered prize cannot be reassigned.",
            code="prize_already_delivered",
        )

    if winner.participation.contest_id != contest.pk:

        raise ValidationError(
            "The winner participation does not belong "
            "to this contest.",
            code="invalid_winner_participation",
        )

    return winner


# =========================================================
# LOCK ORIGINAL DRAW
# =========================================================

def get_locked_original_draw(
    *,
    winner: Winner,
    contest: Contest,
) -> ContestDraw:

    try:

        return (
            ContestDraw.objects
            .select_for_update()
            .get(
                pk=winner.draw_id,
                contest=contest,
            )
        )

    except ContestDraw.DoesNotExist:

        raise ValidationError(
            "The original contest draw was not found.",
            code="draw_not_found",
        )


# =========================================================
# REPLACEMENT HISTORY
# =========================================================

def get_replacement_history(
    draw: ContestDraw,
) -> list[dict]:

    audit_data = draw.audit_data

    if not isinstance(audit_data, dict):

        raise ValidationError(
            "Invalid draw audit data.",
            code="invalid_draw_audit_data",
        )

    # Defensive consistency check:
    # a finalized draw must never accept replacements.

    if "results_finalization" in audit_data:

        raise ValidationError(
            "The draw contains an official "
            "results finalization record.",
            code="results_already_finalized",
        )

    replacements = audit_data.get(
        "replacements",
        [],
    )

    if (
        not isinstance(replacements, list)
        or any(
            not isinstance(item, dict)
            or "replaced_winner_id" not in item
            for item in replacements
        )
    ):

        raise ValidationError(
            "Invalid replacement audit history.",
            code="invalid_replacement_history",
        )

    return list(replacements)


# =========================================================
# PREVENT DUPLICATE REPLACEMENT
# =========================================================

def validate_winner_not_already_replaced(
    *,
    winner: Winner,
    replacements: list[dict],
) -> None:

    for replacement in replacements:

        if (
            replacement.get("replaced_winner_id")
            == winner.pk
        ):

            raise ValidationError(
                "A replacement has already been performed "
                "for this winner.",
                code="winner_already_replaced",
            )


# =========================================================
# LOCK PRIZE
# =========================================================

def get_locked_replacement_prize(
    *,
    winner: Winner,
    contest: Contest,
) -> Prize:

    try:

        return (
            Prize.objects
            .select_for_update()
            .get(
                pk=winner.prize_id,
                contest=contest,
            )
        )

    except Prize.DoesNotExist:

        raise ValidationError(
            "The original prize was not found.",
            code="prize_not_found",
        )


# =========================================================
# VALIDATE PRIZE CAPACITY
# =========================================================

def validate_prize_capacity(
    *,
    contest: Contest,
    prize: Prize,
) -> None:

    if prize.quantity < 1:

        raise ValidationError(
            "Invalid prize quantity.",
            code="invalid_prize_quantity",
        )

    assigned_prizes_count = (
        Winner.objects
        .filter(
            draw__contest=contest,
            prize=prize,
        )
        .exclude(
            status=Winner.Status.DISQUALIFIED,
        )
        .count()
    )

    if assigned_prizes_count >= prize.quantity:

        raise ValidationError(
            "All available units of this prize "
            "have already been assigned.",
            code="prize_capacity_reached",
        )


# =========================================================
# ELIGIBLE REPLACEMENT PARTICIPANTS
# =========================================================

def get_replacement_candidate_ids(
    *,
    contest: Contest,
) -> list[int]:

    previous_winner_ids = (
        Winner.objects
        .filter(
            draw__contest=contest,
        )
        .values_list(
            "participation_id",
            flat=True,
        )
    )

    return list(
        Participation.objects
        .filter(
            contest=contest,
            is_eligible=True,
            accepted_rules=True,
            user__is_active=True,
        )
        .exclude(
            pk__in=previous_winner_ids,
        )
        .order_by(
            "id",
        )
        .values_list(
            "id",
            flat=True,
        )
    )


# =========================================================
# REPLACEMENT AUDIT
# =========================================================

def record_replacement_audit(
    *,
    draw: ContestDraw,
    replacements: list[dict],
    replaced_winner: Winner,
    new_winner: Winner,
    candidate_ids: list[int],
    operator,
    reason: str,
) -> None:

    audit_entry = {
        "version": 1,

        "algorithm": REPLACEMENT_ALGORITHM,

        "performed_at": (
            timezone.now().isoformat()
        ),

        "performed_by_id": operator.pk,

        "reason": reason,

        "contest_id": draw.contest_id,

        "draw_id": draw.pk,

        "prize_id": new_winner.prize_id,

        "replaced_winner_id": (
            replaced_winner.pk
        ),

        "replaced_participation_id": (
            replaced_winner.participation_id
        ),

        "replacement_winner_id": (
            new_winner.pk
        ),

        "replacement_participation_id": (
            new_winner.participation_id
        ),

        "eligible_candidates_count": (
            len(candidate_ids)
        ),

        "eligible_candidate_ids": (
            candidate_ids
        ),

        "selection_policy": (
            "Random selection among eligible participants "
            "with active accounts who have never been "
            "selected as winners in this contest."
        ),
    }

    replacements.append(
        audit_entry,
    )

    audit_data = dict(
        draw.audit_data,
    )

    audit_data["replacements"] = replacements

    draw.audit_data = audit_data

    draw.save(
        update_fields=[
            "audit_data",
            "updated_at",
        ],
    )


# =========================================================
# WINNER REPLACEMENT SERVICE
# =========================================================

@transaction.atomic
def perform_replacement_draw(
    *,
    winner_id: int,
    operator,
    reason: str,
) -> Winner:

    # -----------------------------------------------------
    # VALIDATE OPERATOR
    # -----------------------------------------------------

    validate_replacement_operator(
        operator,
    )

    # -----------------------------------------------------
    # VALIDATE REASON
    # -----------------------------------------------------

    reason = (reason or "").strip()

    if not reason:

        raise ValidationError(
            "A replacement reason is required.",
            code="replacement_reason_required",
        )

    if len(reason) > 2000:

        raise ValidationError(
            "The replacement reason cannot exceed "
            "2000 characters.",
            code="replacement_reason_too_long",
        )

    # -----------------------------------------------------
    # LOCK AND VALIDATE CONTEST
    # -----------------------------------------------------

    contest = get_locked_replacement_contest(
        winner_id,
    )

    validate_contest_for_replacement(
        contest,
    )

    # -----------------------------------------------------
    # LOCK DISQUALIFIED WINNER
    # -----------------------------------------------------

    replaced_winner = (
        get_locked_disqualified_winner(
            winner_id=winner_id,
            contest=contest,
        )
    )

    # -----------------------------------------------------
    # LOCK ORIGINAL DRAW
    # -----------------------------------------------------

    draw = get_locked_original_draw(
        winner=replaced_winner,
        contest=contest,
    )

    # -----------------------------------------------------
    # VALIDATE REPLACEMENT HISTORY
    # -----------------------------------------------------

    replacements = get_replacement_history(
        draw,
    )

    validate_winner_not_already_replaced(
        winner=replaced_winner,
        replacements=replacements,
    )

    # -----------------------------------------------------
    # LOCK AND VALIDATE PRIZE
    # -----------------------------------------------------

    prize = get_locked_replacement_prize(
        winner=replaced_winner,
        contest=contest,
    )

    validate_prize_capacity(
        contest=contest,
        prize=prize,
    )

    # -----------------------------------------------------
    # RETRIEVE ELIGIBLE CANDIDATES
    # -----------------------------------------------------

    candidate_ids = get_replacement_candidate_ids(
        contest=contest,
    )

    if not candidate_ids:

        raise ValidationError(
            "No eligible replacement participants "
            "are available.",
            code="no_replacement_candidates",
        )

    # -----------------------------------------------------
    # RANDOM SELECTION
    # -----------------------------------------------------

    random_generator = secrets.SystemRandom()

    selected_participation_id = (
        random_generator.choice(
            candidate_ids,
        )
    )

    # -----------------------------------------------------
    # CREATE REPLACEMENT WINNER
    # -----------------------------------------------------

    new_winner = Winner(
        draw=draw,
        participation_id=selected_participation_id,
        prize=prize,
        status=Winner.Status.SELECTED,
        is_published=False,
        published_at=None,
        delivered_at=None,
        notes=(
            f"[{timezone.now().isoformat()}] "
            f"Operator ID: {operator.pk} | "
            f"Action: REPLACEMENT_SELECTED | "
            f"Replaced winner ID: {replaced_winner.pk} | "
            f"Reason: {reason}"
        ),
    )

    new_winner.full_clean()

    new_winner.save()

    # -----------------------------------------------------
    # UPDATE REPLACED WINNER AUDIT NOTES
    # -----------------------------------------------------

    replacement_note = (
        f"[{timezone.now().isoformat()}] "
        f"Operator ID: {operator.pk} | "
        f"Action: WINNER_REPLACED | "
        f"Replacement winner ID: {new_winner.pk} | "
        f"Reason: {reason}"
    )

    replaced_winner.notes = "\n".join(
        part
        for part in (
            (replaced_winner.notes or "").strip(),
            replacement_note,
        )
        if part
    )

    replaced_winner.save(
        update_fields=[
            "notes",
            "updated_at",
        ],
    )

    # -----------------------------------------------------
    # RECORD REPLACEMENT AUDIT
    # -----------------------------------------------------

    record_replacement_audit(
        draw=draw,
        replacements=replacements,
        replaced_winner=replaced_winner,
        new_winner=new_winner,
        candidate_ids=candidate_ids,
        operator=operator,
        reason=reason,
    )

    # -----------------------------------------------------
    # RETURN NEW WINNER
    # -----------------------------------------------------

    return new_winner