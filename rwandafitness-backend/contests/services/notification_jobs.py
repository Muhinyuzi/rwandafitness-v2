from __future__ import annotations

import logging
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import Contest, ContestNotificationJob

from contests.services.closure import (
    process_contest_closure_notifications,
)
from contests.services.results import (
    process_contest_results_notifications,
)
from contests.services.cancellation import (
    process_contest_cancellation_notifications,
)


logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

NOTIFICATION_BATCH_SIZE = 500
MAX_BATCH_SIZE = 2000
MAX_RETRY_DELAY_SECONDS = 3600

Job = ContestNotificationJob


# =========================================================
# VALIDATION
# =========================================================

def validate_job_contest(
    *,
    contest: Contest,
    job_type: str,
) -> None:

    if job_type not in Job.JobType.values:

        raise ValidationError(
            "Invalid notification job type.",
            code="invalid_job_type",
        )

    # -----------------------------------------------------
    # CANCELLATION
    # -----------------------------------------------------

    # Cancellation notifications can be sent before
    # the original contest end date.

    if job_type == Job.JobType.CANCELLATION:

        if contest.status != Contest.Status.CANCELED:

            raise ValidationError(
                "The contest has not been canceled.",
                code="contest_not_canceled",
            )

        return

    # -----------------------------------------------------
    # CLOSURE AND OFFICIAL RESULTS
    # -----------------------------------------------------

    if contest.ends_at > timezone.now():

        raise ValidationError(
            "The contest has not ended.",
            code="contest_not_ended",
        )

    if job_type == Job.JobType.CLOSURE:

        if contest.status not in (
            Contest.Status.CLOSED,
            Contest.Status.COMPLETED,
        ):

            raise ValidationError(
                "The contest has not been closed.",
                code="contest_not_closed",
            )

    elif job_type == Job.JobType.RESULTS:

        if not contest.results_are_finalized:

            raise ValidationError(
                "Official results have not been finalized.",
                code="results_not_finalized",
            )


# =========================================================
# PROCESSOR SELECTION
# =========================================================

def get_notification_job_processor(
    job_type: str,
):

    processors = {
        Job.JobType.CLOSURE: (
            process_contest_closure_notifications
        ),
        Job.JobType.RESULTS: (
            process_contest_results_notifications
        ),
        Job.JobType.CANCELLATION: (
            process_contest_cancellation_notifications
        ),
    }

    processor = processors.get(job_type)

    if processor is None:

        raise ValidationError(
            "Invalid notification job type.",
            code="invalid_job_type",
        )

    return processor


# =========================================================
# JOB CREATION
# =========================================================

@transaction.atomic
def create_notification_job(
    *,
    contest_id: int,
    job_type: str,
) -> Job:

    # Lock ordering:
    # 1. Contest
    # 2. ContestNotificationJob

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

    validate_job_contest(
        contest=contest,
        job_type=job_type,
    )

    job, _ = Job.objects.get_or_create(
        contest=contest,
        job_type=job_type,
    )

    return job


# =========================================================
# DISPATCHABLE JOBS
# =========================================================

def get_dispatchable_notification_jobs():

    return (
        Job.objects
        .filter(
            status__in=[
                Job.Status.PENDING,
                Job.Status.FAILED,
                Job.Status.PROCESSING,
            ],
            next_attempt_at__lte=timezone.now(),
        )
        .order_by(
            "next_attempt_at",
            "pk",
        )
    )


# =========================================================
# RETRY STRATEGY
# =========================================================

def get_retry_delay(
    consecutive_failures: int,
) -> timedelta:

    seconds = min(
        60 * 2 ** min(
            max(consecutive_failures - 1, 0),
            6,
        ),
        MAX_RETRY_DELAY_SECONDS,
    )

    return timedelta(seconds=seconds)


# =========================================================
# BATCH RESULT VALIDATION
# =========================================================

def validate_batch_result(
    *,
    result: dict,
    job: Job,
    batch_size: int,
) -> None:

    # -----------------------------------------------------
    # VALIDATE RESULT STRUCTURE
    # -----------------------------------------------------

    if not isinstance(result, dict):

        raise ValueError(
            "Invalid notification batch result."
        )

    # -----------------------------------------------------
    # VALIDATE CONTEST IDENTITY
    # -----------------------------------------------------

    if (
        type(result.get("contest_id")) is not int
        or result["contest_id"] != job.contest_id
    ):

        raise ValueError(
            "Invalid notification batch contest."
        )

    # -----------------------------------------------------
    # VALIDATE COUNTER TYPES AND VALUES
    # -----------------------------------------------------

    keys = (
        "processed_count",
        "created_count",
        "existing_count",
        "skipped_count",
        "last_participation_id",
    )

    if any(
        type(result.get(key)) is not int
        or result[key] < 0
        for key in keys
    ):

        raise ValueError(
            "Invalid notification batch counters."
        )

    count = result["processed_count"]

    cursor = result["last_participation_id"]

    # -----------------------------------------------------
    # VALIDATE BATCH CONSISTENCY
    # -----------------------------------------------------

    if (
        count > batch_size
        or count != sum(
            result[key]
            for key in keys[1:4]
        )
        or cursor < job.last_participation_id
        or (
            count > 0
            and cursor <= job.last_participation_id
        )
        or (
            count == 0
            and cursor != job.last_participation_id
        )
        or type(result.get("has_more")) is not bool
        or (
            result["has_more"]
            and count != batch_size
        )
    ):

        raise ValueError(
            "Inconsistent notification batch result."
        )


# =========================================================
# TRANSACTIONAL LOCKING
# =========================================================

def lock_notification_job(
    *,
    job_id: int,
) -> tuple[Contest, Job]:
    """
    Acquire database locks in a consistent order.

    Lock order:
        1. Contest
        2. ContestNotificationJob

    Must be called inside an active transaction.
    """

    if not transaction.get_connection().in_atomic_block:

        raise RuntimeError(
            "Notification job locking requires "
            "an active transaction."
        )

    # Read the parent identifier without acquiring
    # a notification job row lock.

    try:

        contest_id = (
            Job.objects
            .values_list("contest_id", flat=True)
            .get(pk=job_id)
        )

    except Job.DoesNotExist as exc:

        raise ValidationError(
            "Notification job not found.",
            code="job_not_found",
        ) from exc

    # Always lock the parent contest first.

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

    # Lock the notification job only after
    # acquiring the contest lock.
    #
    # The contest_id condition also protects against
    # an unexpected change of the job association.

    try:

        job = (
            Job.objects
            .select_for_update()
            .get(
                pk=job_id,
                contest_id=contest.pk,
            )
        )

    except Job.DoesNotExist as exc:

        raise ValidationError(
            "Notification job not found or modified.",
            code="job_not_found",
        ) from exc

    return contest, job


# =========================================================
# NOTIFICATION JOB PROCESSING
# =========================================================

@transaction.atomic
def process_notification_job(
    *,
    job_id: int,
    batch_size: int = NOTIFICATION_BATCH_SIZE,
) -> Job:
    """
    Process one notification batch.

    Notifications and job progress are committed together.

    A failed batch is rolled back while retry metadata
    is preserved by the outer transaction.

    Completed and canceled jobs are terminal.
    """

    # -----------------------------------------------------
    # VALIDATE BATCH SIZE
    # -----------------------------------------------------

    if (
        type(batch_size) is not int
        or not 1 <= batch_size <= MAX_BATCH_SIZE
    ):

        raise ValidationError(
            "Invalid batch size.",
            code="invalid_batch_size",
        )

    # -----------------------------------------------------
    # ACQUIRE LOCKS IN A CONSISTENT ORDER
    # -----------------------------------------------------

    contest, job = lock_notification_job(
        job_id=job_id,
    )

    now = timezone.now()

    # -----------------------------------------------------
    # CHECK WHETHER PROCESSING IS REQUIRED
    # -----------------------------------------------------

    if job.status in (
        Job.Status.COMPLETED,
        Job.Status.CANCELED,
    ):

        return job

    # -----------------------------------------------------
    # STOP OBSOLETE JOBS
    # -----------------------------------------------------

    # Defensive protection for obsolete jobs associated
    # with a canceled contest, including historical data.

    if (
        contest.status == Contest.Status.CANCELED
        and job.job_type in (
            Job.JobType.CLOSURE,
            Job.JobType.RESULTS,
        )
    ):

        job.status = Job.Status.CANCELED

        job.completed_at = None

        job.save(
            update_fields=[
                "status",
                "completed_at",
                "updated_at",
            ]
        )

        committed_job_id = job.pk

        transaction.on_commit(
            lambda: logger.info(
                "Obsolete contest notification job canceled: "
                "job_id=%s",
                committed_job_id,
            )
        )

        return job

    # -----------------------------------------------------
    # RESPECT RETRY SCHEDULE
    # -----------------------------------------------------

    if job.next_attempt_at > now:

        return job

    # -----------------------------------------------------
    # RECORD PROCESSING ATTEMPT
    # -----------------------------------------------------

    job.attempts += 1

    job.started_at = job.started_at or now

    job.status = Job.Status.PROCESSING

    job.save(
        update_fields=[
            "attempts",
            "started_at",
            "status",
            "updated_at",
        ]
    )

    # -----------------------------------------------------
    # PROCESS NOTIFICATION BATCH
    # -----------------------------------------------------

    try:

        # A nested transaction creates a savepoint.
        #
        # If processing fails, notifications created
        # during this batch are rolled back.
        #
        # The outer transaction remains available
        # to persist retry metadata.

        with transaction.atomic():

            validate_job_contest(
                contest=contest,
                job_type=job.job_type,
            )

            processor = get_notification_job_processor(
                job.job_type,
            )

            result = processor(
                contest_id=contest.pk,
                batch_size=batch_size,
                after_participation_id=(
                    job.last_participation_id
                ),
            )

            validate_batch_result(
                result=result,
                job=job,
                batch_size=batch_size,
            )

    # -----------------------------------------------------
    # FAILURE HANDLING
    # -----------------------------------------------------

    except Exception as exc:

        logger.exception(
            "Contest notification batch failed: job_id=%s",
            job_id,
        )

        job.status = Job.Status.FAILED

        job.consecutive_failures += 1

        # Do not expose potentially sensitive exception
        # details in administrative job metadata.

        job.last_error = type(exc).__name__

        job.next_attempt_at = (
            timezone.now()
            + get_retry_delay(
                job.consecutive_failures
            )
        )

        job.save(
            update_fields=[
                "status",
                "consecutive_failures",
                "last_error",
                "next_attempt_at",
                "updated_at",
            ]
        )

        return job

    # -----------------------------------------------------
    # UPDATE SUCCESSFUL BATCH PROGRESS
    # -----------------------------------------------------

    job.last_participation_id = result[
        "last_participation_id"
    ]

    for field in (
        "processed_count",
        "created_count",
        "existing_count",
        "skipped_count",
    ):

        setattr(
            job,
            field,
            getattr(job, field) + result[field],
        )

    job.consecutive_failures = 0

    job.last_error = ""

    job.next_attempt_at = timezone.now()

    # -----------------------------------------------------
    # DETERMINE FINAL BATCH STATUS
    # -----------------------------------------------------

    if result["has_more"]:

        job.status = Job.Status.PENDING

    else:

        job.status = Job.Status.COMPLETED

        job.completed_at = timezone.now()

    # -----------------------------------------------------
    # PERSIST JOB PROGRESS
    # -----------------------------------------------------

    job.save(
        update_fields=[
            "last_participation_id",
            "processed_count",
            "created_count",
            "existing_count",
            "skipped_count",
            "consecutive_failures",
            "last_error",
            "next_attempt_at",
            "status",
            "completed_at",
            "updated_at",
        ]
    )

    # -----------------------------------------------------
    # LOG ONLY AFTER SUCCESSFUL TRANSACTION COMMIT
    # -----------------------------------------------------

    committed_job_id = job.pk

    committed_status = job.status

    committed_count = job.processed_count

    transaction.on_commit(
        lambda: logger.info(
            "Contest notification batch committed: "
            "job_id=%s status=%s processed=%s",
            committed_job_id,
            committed_status,
            committed_count,
        )
    )

    return job