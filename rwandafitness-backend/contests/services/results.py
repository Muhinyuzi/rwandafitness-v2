from __future__ import annotations

from collections import Counter

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import (
    Contest,
    ContestDraw,
    ContestNotificationJob,
    Participation,
    Prize,
    Winner,
)

from contests.services.notifications import (
    notify_contest_results,
)


# =========================================================
# CONSTANTS
# =========================================================

FINALIZABLE_WINNER_STATUSES = frozenset({
    Winner.Status.CONFIRMED,
    Winner.Status.DELIVERED,
})


# =========================================================
# VALIDATE OPERATOR
# =========================================================

def validate_results_operator(
    operator,
) -> None:

    if (
        not operator
        or not operator.is_authenticated
        or not operator.is_active
    ):

        raise ValidationError(
            "An authenticated active operator is required.",
            code="authentication_required",
        )

    required_permissions = [
        "contests.change_contest",
        "contests.view_contestdraw",
        "contests.view_winner",
        "contests.view_participation",
        "contests.view_prize",
    ]

    if (
        not operator.is_staff
        or not operator.has_perms(required_permissions)
    ):

        raise ValidationError(
            "You do not have permission to finalize results.",
            code="permission_denied",
        )


# =========================================================
# VALIDATE ACTIVE TRANSACTION
# =========================================================

def validate_active_transaction() -> None:

    if not transaction.get_connection().in_atomic_block:

        raise RuntimeError(
            "Results locking requires an active transaction."
        )


# =========================================================
# LOCK CONTEST
# =========================================================

def get_locked_results_contest(
    contest_id: int,
) -> Contest:

    validate_active_transaction()

    try:

        return (
            Contest.objects
            .select_for_update()
            .get(pk=contest_id)
        )

    except Contest.DoesNotExist as exc:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc


# =========================================================
# VALIDATE CONTEST STATUS
# =========================================================

def validate_contest_for_finalization(
    contest: Contest,
) -> None:

    if contest.status != Contest.Status.COMPLETED:

        raise ValidationError(
            "The contest draw must be completed first.",
            code="contest_not_completed",
        )

    if timezone.now() < contest.ends_at:

        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
        )


# =========================================================
# LOCK CONTEST DRAW
# =========================================================

def get_locked_contest_draw(
    *,
    contest: Contest,
) -> ContestDraw:

    validate_active_transaction()

    try:

        return (
            ContestDraw.objects
            .select_for_update()
            .get(contest=contest)
        )

    except ContestDraw.DoesNotExist as exc:

        raise ValidationError(
            "No completed draw was found.",
            code="draw_not_found",
        ) from exc

    except ContestDraw.MultipleObjectsReturned as exc:

        raise ValidationError(
            "Multiple draws were found for this contest.",
            code="multiple_contest_draws",
        ) from exc


# =========================================================
# VALIDATE ACTIVE WINNERS
# =========================================================

def validate_active_winners(
    *,
    contest: Contest,
    winners: list[Winner],
) -> None:

    now = timezone.now()

    seen_participation_ids = set()

    for winner in winners:

        participation = winner.participation

        # -------------------------------------------------
        # CONTEST CONSISTENCY
        # -------------------------------------------------

        if (
            winner.draw.contest_id != contest.pk
            or participation.contest_id != contest.pk
            or winner.prize.contest_id != contest.pk
        ):

            raise ValidationError(
                f"Winner #{winner.pk} has inconsistent records.",
                code="invalid_winner_contest",
            )

        # -------------------------------------------------
        # PREVENT DUPLICATE ACTIVE WINNERS
        # -------------------------------------------------

        if participation.pk in seen_participation_ids:

            raise ValidationError(
                (
                    f"Participation #{participation.pk} "
                    "has multiple active winner records."
                ),
                code="duplicate_active_winner",
            )

        seen_participation_ids.add(
            participation.pk,
        )

        # -------------------------------------------------
        # PARTICIPATION ELIGIBILITY
        # -------------------------------------------------

        if (
            not participation.is_eligible
            or not participation.accepted_rules
        ):

            raise ValidationError(
                f"Winner #{winner.pk} is not eligible.",
                code="winner_not_eligible",
            )

        # -------------------------------------------------
        # WINNER STATUS
        # -------------------------------------------------

        if winner.status not in FINALIZABLE_WINNER_STATUSES:

            raise ValidationError(
                (
                    f"Winner #{winner.pk} must be "
                    "confirmed before finalization."
                ),
                code="winner_not_confirmed",
            )

        # -------------------------------------------------
        # ACTIVE PARTICIPANT ACCOUNT
        # -------------------------------------------------

        # Account deactivation must not invalidate
        # an actual prize delivery retroactively.

        if (
            winner.status != Winner.Status.DELIVERED
            and not participation.user.is_active
        ):

            raise ValidationError(
                (
                    f"Winner #{winner.pk} has "
                    "an inactive participant account."
                ),
                code="inactive_participant",
            )

        # -------------------------------------------------
        # WINNER PUBLICATION
        # -------------------------------------------------

        if (
            not winner.is_published
            or winner.published_at is None
            or winner.published_at > now
            or winner.published_at < contest.ends_at
        ):

            raise ValidationError(
                (
                    f"Winner #{winner.pk} must be "
                    "officially published."
                ),
                code="winner_not_published",
            )

        # -------------------------------------------------
        # PRIZE DELIVERY CONSISTENCY
        # -------------------------------------------------

        if winner.status == Winner.Status.DELIVERED:

            if (
                winner.delivered_at is None
                or winner.delivered_at > now
                or winner.delivered_at < contest.ends_at
            ):

                raise ValidationError(
                    (
                        f"Winner #{winner.pk} has an "
                        "invalid delivery date."
                    ),
                    code="invalid_delivery_date",
                )

        elif winner.delivered_at is not None:

            raise ValidationError(
                (
                    f"Winner #{winner.pk} has a delivery "
                    "date but is not marked as delivered."
                ),
                code="invalid_delivery_date",
            )


# =========================================================
# VALIDATE PRIZE ALLOCATION
# =========================================================

def validate_prize_allocation(
    *,
    prizes: list[Prize],
    winners: list[Winner],
) -> dict:

    if not prizes:

        raise ValidationError(
            "The contest does not contain any prizes.",
            code="contest_has_no_prizes",
        )

    allocated_counts = Counter(
        winner.prize_id
        for winner in winners
    )

    prize_ids = {
        prize.pk
        for prize in prizes
    }

    if set(allocated_counts) - prize_ids:

        raise ValidationError(
            "An active winner references an invalid prize.",
            code="invalid_winner_prize",
        )

    total_prizes = 0

    allocated_prizes = 0

    unassigned_prizes = 0

    prize_summary = []

    for prize in prizes:

        if prize.quantity < 1:

            raise ValidationError(
                f"Prize #{prize.pk} has an invalid quantity.",
                code="invalid_prize_quantity",
            )

        allocated = allocated_counts.get(
            prize.pk,
            0,
        )

        if allocated > prize.quantity:

            raise ValidationError(
                (
                    f"Prize #{prize.pk} has more winners "
                    "than available prizes."
                ),
                code="prize_overallocated",
            )

        unassigned = prize.quantity - allocated

        total_prizes += prize.quantity

        allocated_prizes += allocated

        unassigned_prizes += unassigned

        prize_summary.append({
            "prize_id": prize.pk,
            "prize_name": prize.name,
            "quantity": prize.quantity,
            "allocated": allocated,
            "unassigned": unassigned,
        })

    return {
        "total_prizes": total_prizes,
        "allocated_prizes": allocated_prizes,
        "unassigned_prizes": unassigned_prizes,
        "prizes": prize_summary,
    }


# =========================================================
# RECORD FINALIZATION AUDIT
# =========================================================

def record_results_finalization_audit(
    *,
    contest: Contest,
    draw: ContestDraw,
    operator,
    winners: list[Winner],
    prize_allocation: dict,
    allow_unassigned_prizes: bool,
    reason: str,
) -> None:

    validate_active_transaction()

    if not isinstance(draw.audit_data, dict):

        raise ValidationError(
            "The draw audit data is invalid.",
            code="invalid_draw_audit_data",
        )

    audit_data = dict(draw.audit_data)

    if "results_finalization" in audit_data:

        raise ValidationError(
            "A finalization audit already exists.",
            code="finalization_audit_exists",
        )

    audit_data["results_finalization"] = {
        "version": 1,

        "contest_id": contest.pk,

        "draw_id": draw.pk,

        "finalized_at": (
            contest.results_finalized_at.isoformat()
        ),

        "finalized_by_id": operator.pk,

        "active_winners_count": len(winners),

        "active_winner_ids": [
            winner.pk
            for winner in winners
        ],

        "winner_participation_ids": [
            winner.participation_id
            for winner in winners
        ],

        "total_prizes": (
            prize_allocation["total_prizes"]
        ),

        "allocated_prizes": (
            prize_allocation["allocated_prizes"]
        ),

        "unassigned_prizes": (
            prize_allocation["unassigned_prizes"]
        ),

        "prize_allocation": (
            prize_allocation["prizes"]
        ),

        "allow_unassigned_prizes": (
            allow_unassigned_prizes
        ),

        "reason": reason,
    }

    draw.audit_data = audit_data

    draw.save(
        update_fields=[
            "audit_data",
            "updated_at",
        ],
    )


# =========================================================
# FINALIZE CONTEST RESULTS
# =========================================================

@transaction.atomic
def finalize_contest_results(
    *,
    contest_id: int,
    operator,
    allow_unassigned_prizes: bool = False,
    reason: str = "",
) -> Contest:

    # Local import to avoid circular dependencies.

    from contests.services.notification_jobs import (
        create_notification_job,
    )

    # -----------------------------------------------------
    # VALIDATE OPERATOR
    # -----------------------------------------------------

    validate_results_operator(
        operator,
    )

    # -----------------------------------------------------
    # LOCK CONTEST
    # -----------------------------------------------------

    contest = get_locked_results_contest(
        contest_id,
    )

    # -----------------------------------------------------
    # VALIDATE CONTEST
    # -----------------------------------------------------

    validate_contest_for_finalization(
        contest,
    )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    if contest.results_finalized_at is not None:

        if not (
            contest.ends_at
            <= contest.results_finalized_at
            <= timezone.now()
        ):

            raise ValidationError(
                "The results finalization date is invalid.",
                code="invalid_finalization_date",
            )

        # Recover a missing notification job without
        # resetting an existing job or its progress.

        create_notification_job(
            contest_id=contest.pk,
            job_type=ContestNotificationJob.JobType.RESULTS,
        )

        return contest

    # -----------------------------------------------------
    # VALIDATE FINALIZATION PARAMETERS
    # -----------------------------------------------------

    if type(allow_unassigned_prizes) is not bool:

        raise ValidationError(
            "Unassigned prize approval must be a boolean.",
            code="invalid_unassigned_prizes_approval",
        )

    if not isinstance(reason, str):

        raise ValidationError(
            "The finalization reason must be a string.",
            code="invalid_finalization_reason",
        )

    reason = reason.strip()

    if len(reason) > 2000:

        raise ValidationError(
            "The reason cannot exceed 2000 characters.",
            code="invalid_finalization_reason",
        )

    # -----------------------------------------------------
    # LOCK DRAW
    # -----------------------------------------------------

    draw = get_locked_contest_draw(
        contest=contest,
    )

    # -----------------------------------------------------
    # LOCK ACTIVE WINNERS
    # -----------------------------------------------------

    winners = list(
        Winner.objects
        .select_for_update()
        .filter(draw=draw)
        .exclude(
            status=Winner.Status.DISQUALIFIED,
        )
        .select_related(
            "draw",
            "participation",
            "participation__user",
            "prize",
        )
        .order_by("pk")
    )

    # -----------------------------------------------------
    # VALIDATE ACTIVE WINNERS
    # -----------------------------------------------------

    validate_active_winners(
        contest=contest,
        winners=winners,
    )

    # -----------------------------------------------------
    # LOCK PRIZES
    # -----------------------------------------------------

    prizes = list(
        Prize.objects
        .select_for_update()
        .filter(contest=contest)
        .order_by("pk")
    )

    # -----------------------------------------------------
    # VALIDATE PRIZE ALLOCATION
    # -----------------------------------------------------

    prize_allocation = validate_prize_allocation(
        prizes=prizes,
        winners=winners,
    )

    unassigned_prizes = (
        prize_allocation["unassigned_prizes"]
    )

    # -----------------------------------------------------
    # HANDLE UNASSIGNED PRIZES
    # -----------------------------------------------------

    if unassigned_prizes > 0:

        if allow_unassigned_prizes is not True:

            raise ValidationError(
                (
                    f"{unassigned_prizes} prize(s) remain "
                    "unassigned. Explicit approval is required."
                ),
                code="unassigned_prizes",
            )

        if not reason:

            raise ValidationError(
                (
                    "A reason is required to finalize "
                    "results with unassigned prizes."
                ),
                code="finalization_reason_required",
            )

    # -----------------------------------------------------
    # FINALIZE RESULTS
    # -----------------------------------------------------

    contest.results_finalized_at = timezone.now()

    contest.results_finalized_by = operator

    contest.save(
        update_fields=[
            "results_finalized_at",
            "results_finalized_by",
            "updated_at",
        ],
    )

    # -----------------------------------------------------
    # RECORD AUDIT
    # -----------------------------------------------------

    record_results_finalization_audit(
        contest=contest,
        draw=draw,
        operator=operator,
        winners=winners,
        prize_allocation=prize_allocation,
        allow_unassigned_prizes=allow_unassigned_prizes,
        reason=reason,
    )

    # -----------------------------------------------------
    # CREATE DURABLE RESULTS NOTIFICATION JOB
    # -----------------------------------------------------

    # Finalization, audit and notification job must
    # be committed in the same database transaction.
    #
    # If job creation fails, the entire finalization
    # is rolled back automatically.
    #
    # The periodic dispatcher will enqueue the job
    # after the transaction has been committed.

    create_notification_job(
        contest_id=contest.pk,
        job_type=ContestNotificationJob.JobType.RESULTS,
    )

    return contest


# =========================================================
# PROCESS OFFICIAL RESULTS NOTIFICATIONS
# =========================================================

def process_contest_results_notifications(
    *,
    contest_id: int,
    batch_size: int = 500,
    after_participation_id: int = 0,
) -> dict:

    # -----------------------------------------------------
    # VALIDATE BATCH PARAMETERS
    # -----------------------------------------------------

    if (
        type(batch_size) is not int
        or not 1 <= batch_size <= 2000
    ):

        raise ValidationError(
            "Batch size must be an integer between 1 and 2000.",
            code="invalid_batch_size",
        )

    if (
        type(after_participation_id) is not int
        or after_participation_id < 0
    ):

        raise ValidationError(
            "Invalid participation cursor.",
            code="invalid_cursor",
        )

    # -----------------------------------------------------
    # RETRIEVE CONTEST
    # -----------------------------------------------------

    try:

        contest = Contest.objects.get(
            pk=contest_id,
        )

    except Contest.DoesNotExist as exc:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc

    # -----------------------------------------------------
    # VALIDATE FINALIZATION
    # -----------------------------------------------------

    validate_contest_for_finalization(
        contest,
    )

    if (
        contest.results_finalized_at is None
        or contest.results_finalized_at > timezone.now()
        or contest.results_finalized_at < contest.ends_at
    ):

        raise ValidationError(
            "The official results have not been finalized.",
            code="results_not_finalized",
        )

    # -----------------------------------------------------
    # RETRIEVE PARTICIPATION BATCH
    # -----------------------------------------------------

    participations = list(
        Participation.objects
        .filter(
            contest_id=contest.pk,
            accepted_rules=True,
            user__is_active=True,
            pk__gt=after_participation_id,
        )
        .select_related(
            "contest",
            "user",
        )
        .order_by("pk")[:batch_size + 1]
    )

    has_more = len(participations) > batch_size

    participations = participations[:batch_size]

    # -----------------------------------------------------
    # INITIALIZE COUNTERS
    # -----------------------------------------------------

    processed_count = 0

    created_count = 0

    existing_count = 0

    skipped_count = 0

    last_participation_id = after_participation_id

    # -----------------------------------------------------
    # CREATE NOTIFICATIONS
    # -----------------------------------------------------

    for participation in participations:

        notification, created = notify_contest_results(
            participation=participation,
        )

        processed_count += 1

        if notification is None:

            skipped_count += 1

        elif created:

            created_count += 1

        else:

            existing_count += 1

        last_participation_id = participation.pk

    # -----------------------------------------------------
    # RETURN BATCH RESULT
    # -----------------------------------------------------

    return {
        "contest_id": contest.pk,

        "processed_count": processed_count,

        "created_count": created_count,

        "existing_count": existing_count,

        "skipped_count": skipped_count,

        "last_participation_id": last_participation_id,

        "has_more": has_more,
    }