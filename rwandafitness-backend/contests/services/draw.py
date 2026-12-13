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
# DRAW CONFIGURATION
# =========================================================

DRAW_ALGORITHM = "system_random_sample_v1"


# =========================================================
# VALIDATE CONTEST FOR DRAW
# =========================================================

def validate_contest_for_draw(
    contest: Contest,
) -> None:

    now = timezone.now()

    # -----------------------------------------------------
    # CONTEST STATUS
    # -----------------------------------------------------

    if contest.status != Contest.Status.CLOSED:

        raise ValidationError(
            "Only closed contests can be drawn.",
            code="invalid_contest_status",
        )

    # -----------------------------------------------------
    # CONTEST END DATE
    # -----------------------------------------------------

    if now < contest.ends_at:

        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
        )

    # -----------------------------------------------------
    # DRAW DATE
    # -----------------------------------------------------

    if contest.draw_at is None:

        raise ValidationError(
            "The contest does not have a draw date.",
            code="draw_date_missing",
        )

    if now < contest.draw_at:

        raise ValidationError(
            "The scheduled draw date has not been reached.",
            code="draw_not_started",
        )

    # -----------------------------------------------------
    # PREVENT MULTIPLE DRAWS
    # -----------------------------------------------------

    if ContestDraw.objects.filter(
        contest=contest,
    ).exists():

        raise ValidationError(
            "A draw has already been performed for this contest.",
            code="draw_already_performed",
        )


# =========================================================
# GET ELIGIBLE PARTICIPANTS
# =========================================================

def get_eligible_participation_ids(
    contest: Contest,
) -> list[int]:
    """
    Return eligible participation IDs for the initial draw.

    Participants must:
    - belong to the contest;
    - satisfy the contest eligibility requirements;
    - have accepted the contest rules;
    - have an active user account.
    """

    return list(
        Participation.objects.filter(
            contest=contest,
            is_eligible=True,
            accepted_rules=True,
            user__is_active=True,
        )
        .order_by("id")
        .values_list(
            "id",
            flat=True,
        )
    )


# =========================================================
# GET CONTEST PRIZES
# =========================================================

def get_contest_prizes(
    contest: Contest,
) -> list[Prize]:

    prizes = list(
        Prize.objects.filter(
            contest=contest,
        )
        .order_by(
            "display_order",
            "id",
        )
    )

    if not prizes:

        raise ValidationError(
            "The contest does not have any prizes.",
            code="prizes_missing",
        )

    for prize in prizes:

        if prize.quantity < 1:

            raise ValidationError(
                f"Invalid quantity for prize {prize.pk}.",
                code="invalid_prize_quantity",
            )

    return prizes


# =========================================================
# PERFORM SECURE CONTEST DRAW
# =========================================================

@transaction.atomic
def perform_contest_draw(
    *,
    contest_id: int,
    performed_by,
    notes: str = "",
) -> ContestDraw:
    """
    Perform the initial contest draw atomically.

    The contest, draw record and winner assignments are
    committed together.

    Each eligible participant can receive at most one prize
    during the initial draw.
    """

    # -----------------------------------------------------
    # VALIDATE OPERATOR
    # -----------------------------------------------------

    if (
        not performed_by
        or not performed_by.is_authenticated
        or not performed_by.is_active
    ):

        raise ValidationError(
            "An authenticated active operator is required.",
            code="authentication_required",
        )

    if (
        not performed_by.is_staff
        or not performed_by.has_perm(
            "contests.add_contestdraw"
        )
        or not performed_by.has_perm(
            "contests.add_winner"
        )
        or not performed_by.has_perm(
            "contests.change_contest"
        )
    ):

        raise ValidationError(
            "You do not have permission to perform this draw.",
            code="permission_denied",
        )

    # -----------------------------------------------------
    # LOCK CONTEST
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # VALIDATE CONTEST
    # -----------------------------------------------------

    validate_contest_for_draw(
        contest,
    )

    # -----------------------------------------------------
    # GET PRIZES
    # -----------------------------------------------------

    prizes = get_contest_prizes(
        contest,
    )

    total_available_prizes = sum(
        prize.quantity
        for prize in prizes
    )

    # -----------------------------------------------------
    # GET ELIGIBLE PARTICIPANTS
    # -----------------------------------------------------

    eligible_participation_ids = (
        get_eligible_participation_ids(
            contest,
        )
    )

    eligible_count = len(
        eligible_participation_ids
    )

    # -----------------------------------------------------
    # DETERMINE WINNERS COUNT
    # -----------------------------------------------------

    winners_count = min(
        eligible_count,
        total_available_prizes,
    )

    # -----------------------------------------------------
    # SECURE RANDOM SELECTION
    # -----------------------------------------------------

    random_generator = secrets.SystemRandom()

    selected_participation_ids = (
        random_generator.sample(
            eligible_participation_ids,
            k=winners_count,
        )
    )

    # -----------------------------------------------------
    # ASSIGN PRIZES
    # -----------------------------------------------------

    assignments = []

    winner_index = 0

    for prize in prizes:

        for _ in range(prize.quantity):

            if winner_index >= winners_count:
                break

            participation_id = (
                selected_participation_ids[
                    winner_index
                ]
            )

            assignments.append(
                {
                    "participation_id": participation_id,
                    "prize_id": prize.pk,
                }
            )

            winner_index += 1

        if winner_index >= winners_count:
            break

    # -----------------------------------------------------
    # PREPARE AUDIT DATA
    # -----------------------------------------------------

    audit_data = {
        "version": 1,

        "algorithm": DRAW_ALGORITHM,

        "contest_id": contest.pk,

        "contest_slug": contest.slug,

        "performed_by_id": performed_by.pk,

        "draw_executed_at": (
            timezone.now().isoformat()
        ),

        "scheduled_draw_at": (
            contest.draw_at.isoformat()
        ),

        "eligible_participants_count": (
            eligible_count
        ),

        "eligible_participation_ids": (
            eligible_participation_ids
        ),

        "total_available_prizes": (
            total_available_prizes
        ),

        "winners_count": winners_count,

        "unassigned_prizes_count": (
            total_available_prizes
            - winners_count
        ),

        "selected_participation_ids": (
            selected_participation_ids
        ),

        "prizes": [
            {
                "prize_id": prize.pk,
                "name": prize.name,
                "quantity": prize.quantity,
                "display_order": prize.display_order,
            }
            for prize in prizes
        ],

        "assignments": assignments,

        "selection_policy": (
            "One prize per eligible participant."
        ),

        # -------------------------------------------------
        # ELIGIBILITY POLICY
        # -------------------------------------------------

        "eligibility_policy": {
            "is_eligible": True,
            "accepted_rules": True,
            "user_is_active": True,
        },

        "prize_assignment_policy": (
            "Prizes assigned in display order."
        ),
    }

    # -----------------------------------------------------
    # CREATE DRAW RECORD
    # -----------------------------------------------------

    draw = ContestDraw.objects.create(
        contest=contest,
        performed_by=performed_by,
        eligible_participants_count=eligible_count,
        winners_count=winners_count,
        notes=notes,
        audit_data=audit_data,
    )

    # -----------------------------------------------------
    # CREATE WINNERS
    # -----------------------------------------------------

    winners = [
        Winner(
            draw=draw,
            participation_id=assignment[
                "participation_id"
            ],
            prize_id=assignment[
                "prize_id"
            ],
            status=Winner.Status.SELECTED,
            is_published=False,
        )
        for assignment in assignments
    ]

    Winner.objects.bulk_create(
        winners,
    )

    # -----------------------------------------------------
    # COMPLETE CONTEST
    # -----------------------------------------------------

    contest.status = Contest.Status.COMPLETED

    contest.save(
        update_fields=[
            "status",
            "updated_at",
        ],
    )

    return draw