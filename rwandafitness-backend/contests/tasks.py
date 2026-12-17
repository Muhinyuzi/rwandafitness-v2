
from __future__ import annotations

import logging

from django.conf import settings
from django.db import transaction
from django.db.models import (
    CharField,
    Exists,
    F,
    OuterRef,
    Q,
    Value,
)
from django.db.models.functions import Cast, Concat
from django.utils import timezone

from procrastinate.contrib.django import app
from procrastinate.exceptions import AlreadyEnqueued

from contests.models import (
    Contest,
    ContestNotificationJob,
    ContestReconciliationCursor,
    Participation,
    Winner,
)

from contests.services.closure import close_contest

from contests.services.notification_jobs import (
    create_notification_job,
    get_dispatchable_notification_jobs,
    process_notification_job,
)

from contests.services.notifications import (
    notify_contest_closed,
    notify_contest_canceled,
    notify_contest_results,
)

from contests.services.participation import (
    send_participation_notification,
)

from contests.services.reconciliation import (
    get_reconciliation_batch_ids,
)

from contests.services.winners import (
    send_winner_publication_notification,
    send_prize_delivery_notification,
    send_winner_disqualification_notification,
)

from notifications.models import Notification


logger = logging.getLogger(__name__)


# =========================================================
# CONSTANTS
# =========================================================

CONTESTS_QUEUE = "contests"

MAX_JOBS = 100

MAX_CONTESTS = 100

RECONCILIATION_BATCH_SIZE = 100

Job = ContestNotificationJob

Scope = ContestReconciliationCursor.Scope


# =========================================================
# AUTOMATION FEATURE FLAG
# =========================================================

def is_contest_automation_enabled() -> bool:

    return getattr(
        settings,
        "CONTESTS_AUTOMATION_ENABLED",
        False,
    )


# =========================================================
# EXECUTE RECONCILIATION BATCH
# =========================================================

def run_reconciliation_batch(
    *,
    scope: str,
    item_ids: list[int],
    handler,
    identifier_name: str,
    **handler_kwargs,
) -> None:

    for item_id in item_ids:

        try:

            handler(
                **{
                    identifier_name: item_id,
                    **handler_kwargs,
                },
            )

        except Exception:

            logger.exception(
                "Contest reconciliation failed: "
                "scope=%s item_id=%s",
                scope,
                item_id,
            )


# =========================================================
# ENQUEUE NOTIFICATION JOB
# =========================================================

def enqueue_contest_notification_job(
    job_id: int,
):

    if not is_contest_automation_enabled():
        return None

    if not (
        get_dispatchable_notification_jobs()
        .filter(pk=job_id)
        .exists()
    ):
        return None

    lock = f"contests:notification-job:{job_id}"

    try:

        return (
            process_contest_notification_job
            .configure(
                lock=lock,
                queueing_lock=lock,
            )
            .defer(
                job_id=job_id,
            )
        )

    except AlreadyEnqueued:

        return None


# =========================================================
# PROCESS NOTIFICATION JOB
# =========================================================

@app.task(
    queue=CONTESTS_QUEUE,
    retry=False,
)
def process_contest_notification_job(
    job_id: int,
):

    if not is_contest_automation_enabled():
        return

    if not Job.objects.filter(pk=job_id).exists():
        return

    job = process_notification_job(
        job_id=job_id,
    )

    if job.status == Job.Status.PENDING:

        enqueue_contest_notification_job(
            job.pk,
        )

    elif job.status == Job.Status.FAILED:

        logger.warning(
            "Contest job %s failed; next attempt: %s",
            job.pk,
            job.next_attempt_at,
        )


# =========================================================
# AUTOMATIC CONTEST CLOSURE
# =========================================================

@app.periodic(
    cron="* * * * *",
)
@app.task(
    queue=CONTESTS_QUEUE,
    lock="contests:closure",
    queueing_lock="contests:closure",
    retry=False,
)
def close_expired_contests(
    timestamp: int,
):

    if not is_contest_automation_enabled():
        return

    contests = Contest.objects.filter(
        status=Contest.Status.PUBLISHED,
        ends_at__lte=timezone.now(),
    )

    contest_ids = get_reconciliation_batch_ids(
        contests,
        scope=Scope.CONTEST_CLOSURE,
        batch_size=MAX_CONTESTS,
    )

    for contest_id in contest_ids:

        try:

            close_contest(
                contest_id=contest_id,
            )

        except Exception:

            logger.exception(
                "Automatic contest closure failed: %s",
                contest_id,
            )


# =========================================================
# RECONCILE COLLECTIVE NOTIFICATION JOBS
# =========================================================

def reconcile_collective_jobs() -> None:

    now = timezone.now()

    job_querysets = (

        (
            Job.JobType.CLOSURE,

            Scope.CLOSURE_JOBS,

            Contest.objects.filter(
                status__in=[
                    Contest.Status.CLOSED,
                    Contest.Status.COMPLETED,
                ],
                ends_at__lte=now,
            ),
        ),

        (
            Job.JobType.RESULTS,

            Scope.RESULTS_JOBS,

            Contest.objects.filter(
                status=Contest.Status.COMPLETED,
                ends_at__lte=now,
                results_finalized_at__lte=now,
                results_finalized_at__gte=F("ends_at"),
            ),
        ),
        (
            Job.JobType.CANCELLATION,

            Scope.CANCELLATION_JOBS,

            Contest.objects.filter(
                status=Contest.Status.CANCELED,
            ),
        ),
    )

    for job_type, scope, contests in job_querysets:

        existing_jobs = Job.objects.filter(
            contest_id=OuterRef("pk"),
            job_type=job_type,
        )

        missing_jobs = (
            contests.annotate(
                has_job=Exists(existing_jobs),
            )
            .filter(
                has_job=False,
            )
        )

        contest_ids = get_reconciliation_batch_ids(
            missing_jobs,
            scope=scope,
            batch_size=MAX_CONTESTS,
        )

        for contest_id in contest_ids:

            try:

                create_notification_job(
                    contest_id=contest_id,
                    job_type=job_type,
                )

            except Exception:

                logger.exception(
                    "Unable to reconcile contest job: %s %s",
                    contest_id,
                    job_type,
                )


# =========================================================
# BUILD NOTIFICATION DEDUPLICATION KEY
# =========================================================

def build_notification_key(
    *,
    contest_path: str,
    suffix_prefix: str,
    identifier_path: str = "pk",
    suffix: str = "",
):

    return Concat(
        Value("contest:"),
        Cast(
            contest_path,
            CharField(),
        ),
        Value(suffix_prefix),
        Cast(
            identifier_path,
            CharField(),
        ),
        Value(suffix),
        output_field=CharField(),
    )


# =========================================================
# FIND MISSING NOTIFICATIONS
# =========================================================

def missing_notification_ids(
    queryset,
    *,
    scope: str,
    contest_path: str,
    suffix_prefix: str,
    identifier_path: str = "pk",
    suffix: str = "",
) -> list[int]:

    expected_key = build_notification_key(
        contest_path=contest_path,
        suffix_prefix=suffix_prefix,
        identifier_path=identifier_path,
        suffix=suffix,
    )

    existing_notifications = (
        Notification.objects.filter(
            deduplication_key=OuterRef(
                "expected_key",
            ),
        )
    )

    missing_notifications = (
        queryset.annotate(
            expected_key=expected_key,
        )
        .annotate(
            has_notification=Exists(
                existing_notifications,
            ),
        )
        .filter(
            has_notification=False,
        )
    )

    return get_reconciliation_batch_ids(
        missing_notifications,
        scope=scope,
        batch_size=RECONCILIATION_BATCH_SIZE,
    )


# =========================================================
# SEND MISSING COLLECTIVE NOTIFICATION
# =========================================================

def send_missing_collective_notification(
    *,
    participation_id: int,
    job_type: str,
) -> None:

    try:

        with transaction.atomic():

            # ---------------------------------------------
            # VALIDATE JOB TYPE
            # ---------------------------------------------

            if job_type not in (
                Job.JobType.CLOSURE,
                Job.JobType.RESULTS,
                Job.JobType.CANCELLATION,
            ):

                raise ValueError(
                    f"Unsupported contest job type: {job_type}"
                )

            # ---------------------------------------------
            # FIND CONTEST ID
            # ---------------------------------------------

            contest_id = (
                Participation.objects
                .filter(pk=participation_id)
                .values_list(
                    "contest_id",
                    flat=True,
                )
                .first()
            )

            if contest_id is None:
                return

            # ---------------------------------------------
            # LOCK CONTEST FIRST
            # ---------------------------------------------

            contest = (
                Contest.objects
                .select_for_update()
                .filter(pk=contest_id)
                .first()
            )

            if contest is None:
                return

            now = timezone.now()

            if (
                job_type != Job.JobType.CANCELLATION
                and contest.ends_at > now
            ):
                return

            # ---------------------------------------------
            # VALIDATE CONTEST STATUS
            # ---------------------------------------------

            if job_type == Job.JobType.CLOSURE:

                if contest.status not in (
                    Contest.Status.CLOSED,
                    Contest.Status.COMPLETED,
                ):
                    return

            elif job_type == Job.JobType.RESULTS:

                if contest.status != Contest.Status.COMPLETED:
                    return

                if contest.results_finalized_at is None:
                    return

                if not (
                    contest.ends_at
                    <= contest.results_finalized_at
                    <= now
                ):
                    return

            elif job_type == Job.JobType.CANCELLATION:

                if contest.status != Contest.Status.CANCELED:
                    return

            # ---------------------------------------------
            # LOCK AND VALIDATE COLLECTIVE JOB
            # ---------------------------------------------

            job = (
                Job.objects
                .select_for_update()
                .filter(
                    contest_id=contest.pk,
                    job_type=job_type,
                    status__in=[
                    Job.Status.COMPLETED,
                    Job.Status.FAILED,
                ],
                )
                .first()
            )

            if job is None:
                return

            # ---------------------------------------------
            # RELOAD PARTICIPATION
            # ---------------------------------------------

            participation = (
                Participation.objects
                .select_for_update()
                .select_related("user")
                .filter(
                    pk=participation_id,
                    contest_id=contest.pk,
                    accepted_rules=True,
                    user__is_active=True,
                )
                .first()
            )

            if participation is None:
                return

            # Reuse the locked contest instance.

            participation.contest = contest

            # ---------------------------------------------
            # CREATE MISSING NOTIFICATION
            # ---------------------------------------------

            if job_type == Job.JobType.CLOSURE:

                notification, created = (
                    notify_contest_closed(
                        participation=participation,
                    )
                )

            elif job_type == Job.JobType.RESULTS:

                notification, created = (
                    notify_contest_results(
                        participation=participation,
                    )
                )

            elif job_type == Job.JobType.CANCELLATION:

                notification, created = (
                    notify_contest_canceled(
                        participation=participation,
                    )
                )

            # ---------------------------------------------
            # LOG SUCCESS AFTER COMMIT
            # ---------------------------------------------

            if notification is not None and created:

                transaction.on_commit(
                    lambda notification_id=notification.pk: (
                        logger.info(
                            (
                                "Reconciled collective contest "
                                "notification %s."
                            ),
                            notification_id,
                        )
                    )
                )

    except Exception:

        logger.exception(
            (
                "Unable to reconcile collective notification "
                "for participation %s, job type %s."
            ),
            participation_id,
            job_type,
        )


# =========================================================
# RECONCILE COLLECTIVE NOTIFICATIONS
# =========================================================

def reconcile_collective_notifications() -> None:

    now = timezone.now()

    participations = Participation.objects.filter(
        accepted_rules=True,
        user__is_active=True,
    )

    # -----------------------------------------------------
    # FAILED OR COMPLETED CLOSURE JOBS
    # -----------------------------------------------------

    recoverable_closure_jobs = Job.objects.filter(
        contest_id=OuterRef("contest_id"),
        job_type=Job.JobType.CLOSURE,
        status__in=[
            Job.Status.COMPLETED,
            Job.Status.FAILED,
        ],
    )

    closure_participations = (
        participations.filter(
            contest__ends_at__lte=now,
            contest__status__in=[
                Contest.Status.CLOSED,
                Contest.Status.COMPLETED,
            ],
        )
        .annotate(
            has_recoverable_job=Exists(
                recoverable_closure_jobs,
            ),
        )
        .filter(
            has_recoverable_job=True,
        )
    )

    closure_participation_ids = missing_notification_ids(
        closure_participations,
        scope=Scope.CLOSURE_NOTIFICATION,
        contest_path="contest_id",
        suffix_prefix=":closed:user:",
        identifier_path="user_id",
    )

    run_reconciliation_batch(
        scope=Scope.CLOSURE_NOTIFICATION,
        item_ids=closure_participation_ids,
        handler=send_missing_collective_notification,
        identifier_name="participation_id",
        job_type=Job.JobType.CLOSURE,
    )

    # -----------------------------------------------------
    # FAILED OR COMPLETED RESULTS JOBS
    # -----------------------------------------------------

    recoverable_results_jobs = Job.objects.filter(
        contest_id=OuterRef("contest_id"),
        job_type=Job.JobType.RESULTS,
        status__in=[
            Job.Status.COMPLETED,
            Job.Status.FAILED,
        ],
    )

    results_participations = (
        participations.filter(
            contest__ends_at__lte=now,
            contest__status=Contest.Status.COMPLETED,
            contest__results_finalized_at__lte=now,
            contest__results_finalized_at__gte=F(
                "contest__ends_at",
            ),
        )
        .annotate(
            has_recoverable_job=Exists(
                recoverable_results_jobs,
            ),
        )
        .filter(
            has_recoverable_job=True,
        )
    )

    results_participation_ids = missing_notification_ids(
        results_participations,
        scope=Scope.RESULTS_NOTIFICATION,
        contest_path="contest_id",
        suffix_prefix=":results:user:",
        identifier_path="user_id",
    )

    run_reconciliation_batch(
        scope=Scope.RESULTS_NOTIFICATION,
        item_ids=results_participation_ids,
        handler=send_missing_collective_notification,
        identifier_name="participation_id",
        job_type=Job.JobType.RESULTS,
    )


    # -----------------------------------------------------
    # FAILED OR COMPLETED CANCELLATION JOBS
    # -----------------------------------------------------

    recoverable_cancellation_jobs = Job.objects.filter(
        contest_id=OuterRef("contest_id"),
        job_type=Job.JobType.CANCELLATION,
        status__in=[
            Job.Status.COMPLETED,
            Job.Status.FAILED,
        ],
    )

    cancellation_participations = (
        participations.filter(
            contest__status=Contest.Status.CANCELED,
        )
        .annotate(
            has_recoverable_job=Exists(
                recoverable_cancellation_jobs,
            ),
        )
        .filter(
            has_recoverable_job=True,
        )
    )

    cancellation_participation_ids = missing_notification_ids(
        cancellation_participations,
        scope=Scope.CANCELLATION_NOTIFICATION,
        contest_path="contest_id",
        suffix_prefix=":canceled:user:",
        identifier_path="user_id",
    )

    run_reconciliation_batch(
        scope=Scope.CANCELLATION_NOTIFICATION,
        item_ids=cancellation_participation_ids,
        handler=send_missing_collective_notification,
        identifier_name="participation_id",
        job_type=Job.JobType.CANCELLATION,
    )


# =========================================================
# RECONCILE DISQUALIFICATION NOTIFICATIONS
# =========================================================

def reconcile_disqualification_notifications() -> None:

    now = timezone.now()

    # Do not require current eligibility or rules acceptance.
    # Their loss may be the reason for disqualification.

    disqualified_winners = Winner.objects.filter(

        status=Winner.Status.DISQUALIFIED,

        is_published=False,

        published_at__isnull=True,

        delivered_at__isnull=True,

        draw__contest__status=Contest.Status.COMPLETED,

        draw__contest__ends_at__lte=now,

        participation__user__is_active=True,

        participation__contest_id=F(
            "draw__contest_id",
        ),

        prize__contest_id=F(
            "draw__contest_id",
        ),
    )

    # -----------------------------------------------------
    # BUILD ORIGINAL WINNER NOTIFICATION KEY
    # -----------------------------------------------------

    original_notification_key = build_notification_key(
        contest_path="draw__contest_id",
        suffix_prefix=":winner:",
        suffix=":published",
    )

    # -----------------------------------------------------
    # REQUIRE ORIGINAL WINNER NOTIFICATION
    # -----------------------------------------------------

    original_notifications = Notification.objects.filter(

        user_id=OuterRef(
            "participation__user_id",
        ),

        notification_type="contest_winner",

        deduplication_key=OuterRef(
            "original_notification_key",
        ),
    )

    disqualified_winners = (
        disqualified_winners.annotate(
            original_notification_key=(
                original_notification_key
            ),
        )
        .annotate(
            has_original_notification=Exists(
                original_notifications,
            ),
        )
        .filter(
            has_original_notification=True,
        )
    )

    # -----------------------------------------------------
    # FIND MISSING CORRECTIVE NOTIFICATIONS
    # -----------------------------------------------------

    winner_ids = missing_notification_ids(
        disqualified_winners,
        scope=Scope.WINNER_DISQUALIFICATION,
        contest_path="draw__contest_id",
        suffix_prefix=":winner:",
        suffix=":disqualified",
    )

    # -----------------------------------------------------
    # RECONCILE NOTIFICATIONS
    # -----------------------------------------------------

    run_reconciliation_batch(
        scope=Scope.WINNER_DISQUALIFICATION,
        item_ids=winner_ids,
        handler=send_winner_disqualification_notification,
        identifier_name="winner_id",
    )


# =========================================================
# RECONCILE INDIVIDUAL NOTIFICATIONS
# =========================================================

@app.periodic(
    cron="*/5 * * * *",
)
@app.task(
    queue=CONTESTS_QUEUE,
    lock="contests:individual-reconciliation",
    queueing_lock="contests:individual-reconciliation",
    retry=False,
)
def reconcile_individual_notifications(
    timestamp: int,
):

    if not is_contest_automation_enabled():
        return

    now = timezone.now()

    # -----------------------------------------------------
    # PARTICIPATIONS
    # -----------------------------------------------------

    participations = Participation.objects.filter(
        accepted_rules=True,
        user__is_active=True,
    )

    participation_ids = missing_notification_ids(
        participations,
        scope=Scope.PARTICIPATION,
        contest_path="contest_id",
        suffix_prefix=":participation:",
    )

    run_reconciliation_batch(
        scope=Scope.PARTICIPATION,
        item_ids=participation_ids,
        handler=send_participation_notification,
        identifier_name="participation_id",
    )

    # -----------------------------------------------------
    # PUBLISHED WINNERS
    # -----------------------------------------------------

    winners = Winner.objects.filter(

        status__in=[
            Winner.Status.CONFIRMED,
            Winner.Status.DELIVERED,
        ],

        is_published=True,

        published_at__isnull=False,

        published_at__lte=now,

        published_at__gte=F(
            "draw__contest__ends_at",
        ),

        draw__contest__status=Contest.Status.COMPLETED,

        draw__contest__ends_at__lte=now,

        participation__accepted_rules=True,

        participation__is_eligible=True,

        participation__user__is_active=True,

        participation__contest_id=F(
            "draw__contest_id",
        ),

        prize__contest_id=F(
            "draw__contest_id",
        ),

    ).filter(

        Q(
            status=Winner.Status.CONFIRMED,
        )

        |

        Q(
            status=Winner.Status.DELIVERED,
            delivered_at__isnull=False,
            delivered_at__lte=now,
            delivered_at__gte=F(
                "draw__contest__ends_at",
            ),
        )
    )

    winner_ids = missing_notification_ids(
        winners,
        scope=Scope.WINNER_PUBLICATION,
        contest_path="draw__contest_id",
        suffix_prefix=":winner:",
        suffix=":published",
    )

    run_reconciliation_batch(
        scope=Scope.WINNER_PUBLICATION,
        item_ids=winner_ids,
        handler=send_winner_publication_notification,
        identifier_name="winner_id",
    )

    # -----------------------------------------------------
    # DELIVERED PRIZES
    # -----------------------------------------------------

    delivered_winners = winners.filter(
        status=Winner.Status.DELIVERED,
        delivered_at__isnull=False,
        delivered_at__lte=now,
        delivered_at__gte=F(
            "draw__contest__ends_at",
        ),
    )

    delivered_winner_ids = missing_notification_ids(
        delivered_winners,
        scope=Scope.PRIZE_DELIVERY,
        contest_path="draw__contest_id",
        suffix_prefix=":winner:",
        suffix=":delivered",
    )

    run_reconciliation_batch(
        scope=Scope.PRIZE_DELIVERY,
        item_ids=delivered_winner_ids,
        handler=send_prize_delivery_notification,
        identifier_name="winner_id",
    )

    # -----------------------------------------------------
    # DISQUALIFIED WINNERS
    # -----------------------------------------------------

    reconcile_disqualification_notifications()

    # -----------------------------------------------------
    # MISSING COLLECTIVE NOTIFICATIONS
    # -----------------------------------------------------

    reconcile_collective_notifications()


# =========================================================
# DISPATCH CONTEST NOTIFICATION JOBS
# =========================================================

@app.periodic(
    cron="* * * * *",
)
@app.task(
    queue=CONTESTS_QUEUE,
    lock="contests:dispatcher",
    queueing_lock="contests:dispatcher",
    retry=False,
)
def dispatch_contest_jobs(
    timestamp: int,
):

    if not is_contest_automation_enabled():
        return

    reconcile_collective_jobs()

    job_ids = get_reconciliation_batch_ids(
        get_dispatchable_notification_jobs(),
        scope=Scope.JOB_DISPATCH,
        batch_size=MAX_JOBS,
    )

    for job_id in job_ids:

        try:

            enqueue_contest_notification_job(
                job_id=job_id,
            )

        except Exception:

            logger.exception(
                "Unable to enqueue contest notification job: %s",
                job_id,
            )
