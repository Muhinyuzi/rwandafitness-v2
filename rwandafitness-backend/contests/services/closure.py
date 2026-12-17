
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
    Participation,
)

from contests.services.notifications import (
    notify_contest_closed,
)


# =========================================================
# CONTEST CLOSURE VALIDATION
# =========================================================

def validate_contest_for_closure(
    contest: Contest,
) -> None:

    if contest.status != Contest.Status.PUBLISHED:

        raise ValidationError(
            "Only published contests can be closed.",
            code="invalid_contest_status",
        )

    if timezone.now() < contest.ends_at:

        raise ValidationError(
            "The contest cannot be closed before its end date.",
            code="contest_not_ended",
        )


# =========================================================
# CLOSE CONTEST
# =========================================================

@transaction.atomic
def close_contest(
    *,
    contest_id: int,
) -> Contest:

    # Local import to avoid circular dependencies.

    from contests.services.notification_jobs import (
        create_notification_job,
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

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    if contest.status == Contest.Status.CLOSED:

        # Recover a missing notification job without
        # resetting an existing job or its progress.

        create_notification_job(
            contest_id=contest.pk,
            job_type=ContestNotificationJob.JobType.CLOSURE,
        )

        return contest

    # -----------------------------------------------------
    # VALIDATE CLOSURE
    # -----------------------------------------------------

    validate_contest_for_closure(
        contest,
    )

    # -----------------------------------------------------
    # UPDATE CONTEST STATUS
    # -----------------------------------------------------

    contest.status = Contest.Status.CLOSED

    contest.save(
        update_fields=[
            "status",
            "updated_at",
        ],
    )

    # -----------------------------------------------------
    # CREATE DURABLE NOTIFICATION JOB
    # -----------------------------------------------------

    # The contest status and notification job must
    # be committed in the same database transaction.
    #
    # If job creation fails, the contest closure
    # is rolled back automatically.
    #
    # The periodic dispatcher will enqueue the job
    # after the transaction has been committed.

    create_notification_job(
        contest_id=contest.pk,
        job_type=ContestNotificationJob.JobType.CLOSURE,
    )

    return contest


# =========================================================
# PROCESS CONTEST CLOSURE NOTIFICATIONS
# =========================================================

def process_contest_closure_notifications(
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
            "Batch size must be between 1 and 2000.",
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

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )

    # -----------------------------------------------------
    # VALIDATE CONTEST STATUS
    # -----------------------------------------------------

    if contest.status not in (
        Contest.Status.CLOSED,
        Contest.Status.COMPLETED,
    ):

        raise ValidationError(
            "The contest has not been closed.",
            code="contest_not_closed",
        )

    if timezone.now() < contest.ends_at:

        raise ValidationError(
            "The contest has not ended yet.",
            code="contest_not_ended",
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
    # PROCESS NOTIFICATIONS
    # -----------------------------------------------------

    for participation in participations:

        notification, created = notify_contest_closed(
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
