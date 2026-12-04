
from __future__ import annotations

import logging

from django.conf import settings
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from procrastinate.contrib.django import app
from procrastinate.exceptions import AlreadyEnqueued

from .models import (
    NewsletterCampaign,
    NewsletterDelivery,
)

from .delivery_services import (
    process_campaign,
)


logger = logging.getLogger(__name__)


# ==========================================================
# CONFIGURATION
# ==========================================================

NEWSLETTER_QUEUE = "newsletter"

NEWSLETTER_BATCH_SIZE = 50

NEWSLETTER_MAX_CAMPAIGNS = 100


# ==========================================================
# SENDING STATUS
# ==========================================================

def is_newsletter_sending_enabled():
    return getattr(
        settings,
        "NEWSLETTER_SENDING_ENABLED",
        False,
    )


# ==========================================================
# CAMPAIGN LOCK
# ==========================================================

def get_campaign_lock(campaign_id: int):
    return f"newsletter:campaign:{campaign_id}"


# ==========================================================
# FIND CAMPAIGNS READY FOR PROCESSING
# ==========================================================

def get_dispatchable_campaigns():

    now = timezone.now()

    pending_deliveries = NewsletterDelivery.objects.filter(
        campaign_id=OuterRef("pk"),
        status=NewsletterDelivery.Status.PENDING,
    )

    sending_deliveries = NewsletterDelivery.objects.filter(
        campaign_id=OuterRef("pk"),
        status=NewsletterDelivery.Status.SENDING,
    )

    return (
        NewsletterCampaign.objects
        .filter(
            authorized_at__isnull=False,
            status__in=[
                NewsletterCampaign.Status.QUEUED,
                NewsletterCampaign.Status.SENDING,
            ],
        )
        .filter(
            Q(scheduled_at__isnull=True)
            |
            Q(scheduled_at__lte=now)
        )
        .annotate(
            has_pending=Exists(
                pending_deliveries,
            ),
            has_sending=Exists(
                sending_deliveries,
            ),
        )
        .filter(
            Q(has_pending=True)
            |
            Q(
                status=NewsletterCampaign.Status.SENDING,
                has_pending=False,
                has_sending=False,
            )
        )
        .order_by(
            "queued_at",
            "authorized_at",
            "pk",
        )
    )


# ==========================================================
# ENQUEUE CAMPAIGN
# ==========================================================

def enqueue_newsletter_campaign(campaign_id: int):
    """
    Enqueue one authorized newsletter campaign.

    The database authorization remains the source
    of truth if queue insertion fails.
    """

    if not is_newsletter_sending_enabled():
        return None

    campaign = (
        NewsletterCampaign.objects
        .filter(pk=campaign_id)
        .first()
    )

    if campaign is None:
        return None

    if not campaign.is_due_for_sending:
        return None

    campaign_lock = get_campaign_lock(
        campaign_id,
    )

    try:
        job_id = (
            process_newsletter_campaign
            .configure(
                lock=campaign_lock,
                queueing_lock=campaign_lock,
            )
            .defer(
                campaign_id=campaign_id,
            )
        )

    except AlreadyEnqueued:

        logger.debug(
            "Newsletter campaign already queued: "
            "campaign_id=%s",
            campaign_id,
        )

        return None

    # Record successful queue insertion.
    #
    # Do not modify updated_at because this is
    # operational queue metadata.

    NewsletterCampaign.objects.filter(
        pk=campaign_id,
        authorized_at=campaign.authorized_at,
        status__in=[
            NewsletterCampaign.Status.QUEUED,
            NewsletterCampaign.Status.SENDING,
        ],
    ).update(
        queued_at=timezone.now(),
    )

    logger.info(
        "Newsletter campaign queued: "
        "campaign_id=%s job_id=%s",
        campaign_id,
        job_id,
    )

    return job_id


# ==========================================================
# PROCESS NEWSLETTER CAMPAIGN
# ==========================================================

@app.task(
    queue=NEWSLETTER_QUEUE,
    retry=False,
)
def process_newsletter_campaign(
    campaign_id: int,
):
    """
    Process one bounded newsletter batch.

    Never automatically retry uncertain SMTP
    submissions.
    """

    if not is_newsletter_sending_enabled():

        logger.info(
            "Newsletter processing disabled: "
            "campaign_id=%s",
            campaign_id,
        )

        return

    campaign = (
        NewsletterCampaign.objects
        .filter(pk=campaign_id)
        .first()
    )

    if campaign is None:

        logger.warning(
            "Newsletter campaign not found: "
            "campaign_id=%s",
            campaign_id,
        )

        return

    if campaign.is_finished:
        return

    if not campaign.is_due_for_sending:

        logger.info(
            "Newsletter campaign not authorized "
            "or not due: campaign_id=%s",
            campaign_id,
        )

        return

    logger.info(
        "Processing newsletter campaign batch: "
        "campaign_id=%s batch_size=%s",
        campaign_id,
        NEWSLETTER_BATCH_SIZE,
    )

    try:
        campaign = process_campaign(
            campaign_id,
            batch_size=NEWSLETTER_BATCH_SIZE,
        )

    except Exception:

        logger.exception(
            "Newsletter campaign processing failed: "
            "campaign_id=%s",
            campaign_id,
        )

        # Let Procrastinate record the task failure.
        #
        # The dispatcher will later reconcile
        # remaining pending deliveries.
        #
        # Never reset SENDING, SENT or UNCERTAIN
        # deliveries here.

        raise

    if campaign.is_finished:

        logger.info(
            "Newsletter processing completed: "
            "campaign_id=%s status=%s",
            campaign_id,
            campaign.status,
        )

        return

    # Continue processing when more pending
    # deliveries remain.

    has_pending_deliveries = (
        campaign.deliveries.filter(
            status=NewsletterDelivery.Status.PENDING,
        ).exists()
    )

    if has_pending_deliveries:

        enqueue_newsletter_campaign(
            campaign_id,
        )

        return

    # No pending deliveries remain.
    #
    # A SENDING delivery may indicate an interrupted
    # operation. Do not automatically reset it.

    has_sending_deliveries = (
        campaign.deliveries.filter(
            status=NewsletterDelivery.Status.SENDING,
        ).exists()
    )

    if has_sending_deliveries:

        logger.warning(
            "Newsletter campaign has unresolved "
            "deliveries: campaign_id=%s",
            campaign_id,
        )


# ==========================================================
# PERIODIC CAMPAIGN DISPATCHER
# ==========================================================

@app.periodic(
    cron="* * * * *",
)
@app.task(
    queue=NEWSLETTER_QUEUE,
    lock="newsletter:dispatcher",
    queueing_lock="newsletter:dispatcher",
    retry=False,
)
def dispatch_newsletter_campaigns(
    timestamp: int,
):
    """
    Discover authorized campaigns every minute.

    Responsibilities:
    - Send immediate campaigns.
    - Start scheduled campaigns when due.
    - Reconcile campaigns missing queue jobs.
    - Resume campaigns with pending deliveries.
    - Finalize completed delivery batches.

    Never authorize a campaign automatically.
    Never reset interrupted SMTP deliveries.
    """

    if not is_newsletter_sending_enabled():
        return

    campaign_ids = list(
        get_dispatchable_campaigns()
        .values_list("pk", flat=True)[
            :NEWSLETTER_MAX_CAMPAIGNS
        ]
    )

    if not campaign_ids:
        return

    queued_count = 0
    failed_count = 0

    for campaign_id in campaign_ids:

        try:
            job_id = enqueue_newsletter_campaign(
                campaign_id,
            )

            if job_id is not None:
                queued_count += 1

        except Exception:

            failed_count += 1

            logger.exception(
                "Unable to enqueue newsletter campaign: "
                "campaign_id=%s",
                campaign_id,
            )

    logger.info(
        "Newsletter dispatch completed: "
        "timestamp=%s candidates=%s "
        "queued=%s failures=%s",
        timestamp,
        len(campaign_ids),
        queued_count,
        failed_count,
    )
