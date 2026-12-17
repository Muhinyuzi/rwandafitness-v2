from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.db import transaction
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
    Participation,
)

from contests.services.notifications import (
    notify_contest_canceled,
)


# =========================================================
# CONSTANTS
# =========================================================

MAX_CANCELLATION_REASON_LENGTH = 2000

Job = ContestNotificationJob

CANCELABLE_STATUSES = {
    Contest.Status.DRAFT,
    Contest.Status.PUBLISHED,
    Contest.Status.CLOSED,
}


# =========================================================
# OPERATOR VALIDATION
# =========================================================

def validate_cancellation_operator(operator) -> None:

    if (
        operator is None
        or not operator.pk
        or not operator.is_authenticated
        or not operator.is_active
        or not operator.is_staff
    ):

        raise PermissionDenied(
            "A valid staff operator is required."
        )

    if not operator.has_perms(
        [
            "contests.change_contest",
            "contests.cancel_contest",
        ]
    ):

        raise PermissionDenied(
            "You do not have permission "
            "to cancel contests."
        )


# =========================================================
# CANCELLATION REASON
# =========================================================

def validate_cancellation_reason(reason: str) -> str:

    if not isinstance(reason, str):

        raise ValidationError(
            "A cancellation reason is required.",
            code="invalid_cancellation_reason",
        )

    reason = reason.strip()

    if not reason:

        raise ValidationError(
            "A cancellation reason is required.",
            code="cancellation_reason_required",
        )

    if len(reason) > MAX_CANCELLATION_REASON_LENGTH:

        raise ValidationError(
            "The cancellation reason cannot exceed "
            "2000 characters.",
            code="cancellation_reason_too_long",
        )

    return reason


# =========================================================
# CONTEST VALIDATION
# =========================================================

def validate_contest_for_cancellation(
    contest: Contest,
) -> None:

    if contest.status not in CANCELABLE_STATUSES:

        raise ValidationError(
            "This contest cannot be canceled "
            "in its current status.",
            code="invalid_contest_status",
        )

    if contest.draws.exists():

        raise ValidationError(
            "A contest cannot be canceled "
            "after a draw has been performed.",
            code="contest_draw_exists",
        )

    if (
        contest.results_finalized_at is not None
        or contest.results_finalized_by_id is not None
    ):

        raise ValidationError(
            "A contest with finalized results "
            "cannot be canceled.",
            code="contest_results_finalized",
        )


# =========================================================
# CANCEL OBSOLETE NOTIFICATION JOBS
# =========================================================

def cancel_obsolete_notification_jobs(
    *,
    contest: Contest,
) -> int:

    if not transaction.get_connection().in_atomic_block:

        raise RuntimeError(
            "Notification job cancellation requires "
            "an active transaction."
        )

    jobs = list(
        Job.objects.select_for_update()
        .filter(
            contest=contest,
            job_type__in=[
                Job.JobType.CLOSURE,
                Job.JobType.RESULTS,
            ],
            status__in=[
                Job.Status.PENDING,
                Job.Status.PROCESSING,
                Job.Status.FAILED,
            ],
        )
        .order_by("pk")
    )

    now = timezone.now()

    for job in jobs:

        job.status = Job.Status.CANCELED
        job.completed_at = None
        job.updated_at = now

        job.save(
            update_fields=[
                "status",
                "completed_at",
                "updated_at",
            ]
        )

    return len(jobs)


# =========================================================
# CANCEL CONTEST
# =========================================================

@transaction.atomic
def cancel_contest(
    *,
    contest_id: int,
    operator,
    reason: str,
) -> Contest:

    # Local import to avoid circular dependencies.

    from contests.services.notification_jobs import (
        create_notification_job,
    )

    # -----------------------------------------------------
    # VALIDATE OPERATOR
    # -----------------------------------------------------

    validate_cancellation_operator(operator)

    reason = validate_cancellation_reason(reason)

    # -----------------------------------------------------
    # LOCK CONTEST
    # -----------------------------------------------------

    try:

        contest = (
            Contest.objects.select_for_update()
            .get(pk=contest_id)
        )

    except Contest.DoesNotExist as exc:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc

    # -----------------------------------------------------
    # IDEMPOTENT CANCELLATION
    # -----------------------------------------------------

    if contest.status == Contest.Status.CANCELED:

        cancel_obsolete_notification_jobs(
            contest=contest,
        )

        create_notification_job(
            contest_id=contest.pk,
            job_type=Job.JobType.CANCELLATION,
        )

        return contest

    # -----------------------------------------------------
    # VALIDATE CONTEST
    # -----------------------------------------------------

    validate_contest_for_cancellation(contest)

    # -----------------------------------------------------
    # CANCEL CONTEST
    # -----------------------------------------------------

    contest.status = Contest.Status.CANCELED

    contest.canceled_at = timezone.now()

    contest.canceled_by = operator

    contest.cancellation_reason = reason

    contest.is_featured = False

    contest.save(
        update_fields=[
            "status",
            "canceled_at",
            "canceled_by",
            "cancellation_reason",
            "is_featured",
            "updated_at",
        ]
    )

    # -----------------------------------------------------
    # STOP OBSOLETE NOTIFICATION JOBS
    # -----------------------------------------------------

    cancel_obsolete_notification_jobs(
        contest=contest,
    )

    # -----------------------------------------------------
    # CREATE CANCELLATION NOTIFICATION JOB
    # -----------------------------------------------------

    create_notification_job(
        contest_id=contest.pk,
        job_type=Job.JobType.CANCELLATION,
    )

    return contest


# =========================================================
# PROCESS CANCELLATION NOTIFICATIONS
# =========================================================

@transaction.atomic
def process_contest_cancellation_notifications(
    *,
    contest_id: int,
    batch_size: int = 500,
    after_participation_id: int = 0,
) -> dict:

    # -----------------------------------------------------
    # VALIDATE BATCH SIZE
    # -----------------------------------------------------

    if (
        type(batch_size) is not int
        or not 1 <= batch_size <= 2000
    ):

        raise ValidationError(
            "Batch size must be between 1 and 2000.",
            code="invalid_batch_size",
        )

    # -----------------------------------------------------
    # VALIDATE CURSOR
    # -----------------------------------------------------

    if (
        type(after_participation_id) is not int
        or after_participation_id < 0
    ):

        raise ValidationError(
            "Invalid participation cursor.",
            code="invalid_cursor",
        )

    # -----------------------------------------------------
    # GET AND LOCK CONTEST
    # -----------------------------------------------------

    try:

        contest = (
            Contest.objects.select_for_update()
            .get(pk=contest_id)
        )

    except Contest.DoesNotExist as exc:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc

    # -----------------------------------------------------
    # VALIDATE STATUS
    # -----------------------------------------------------

    if contest.status != Contest.Status.CANCELED:

        raise ValidationError(
            "The contest has not been canceled.",
            code="contest_not_canceled",
        )

    # -----------------------------------------------------
    # GET PARTICIPANTS
    # -----------------------------------------------------

    participations = list(
        Participation.objects.filter(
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
    # COUNTERS
    # -----------------------------------------------------

    processed_count = 0

    created_count = 0

    existing_count = 0

    skipped_count = 0

    last_participation_id = after_participation_id

    # -----------------------------------------------------
    # SEND NOTIFICATIONS
    # -----------------------------------------------------

    for participation in participations:

        participation.contest = contest

        notification, created = (
            notify_contest_canceled(
                participation=participation,
            )
        )

        processed_count += 1

        last_participation_id = participation.pk

        if notification is None:

            skipped_count += 1

        elif created:

            created_count += 1

        else:

            existing_count += 1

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