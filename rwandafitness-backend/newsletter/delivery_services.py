
from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import (
    Subscriber,
    NewsletterCampaign,
    NewsletterDelivery,
)

from .campaign_services import (
    CampaignError,
    CampaignStatusError,
    CampaignValidationError,
    build_campaign_message,
    get_newsletter_configuration,
    validate_newsletter_configuration,
    validate_campaign,
)


logger = logging.getLogger(__name__)


# ==========================================================
# EXCEPTIONS
# ==========================================================

class DeliveryError(CampaignError):
    pass


class DeliveryConfigurationError(DeliveryError):
    pass


# ==========================================================
# VALIDATE DELIVERY CONFIGURATION
# ==========================================================

def validate_delivery_configuration():
    if not getattr(
        settings,
        "NEWSLETTER_SENDING_ENABLED",
        False,
    ):
        raise DeliveryConfigurationError(
            "Newsletter sending is disabled."
        )

    configuration = get_newsletter_configuration()

    validate_newsletter_configuration(
        configuration,
        is_test=False,
    )


# ==========================================================
# VALIDATE CAMPAIGN AUTHORIZATION
# ==========================================================

def validate_campaign_authorization(
    campaign: NewsletterCampaign,
):
    if not campaign.is_authorized:
        raise CampaignStatusError(
            "Campaign sending has not been authorized."
        )

    if campaign.status not in [
        NewsletterCampaign.Status.QUEUED,
        NewsletterCampaign.Status.SENDING,
    ]:
        raise CampaignStatusError(
            "Only authorized queued or sending "
            "campaigns can be processed."
        )

    if (
        campaign.scheduled_at
        and campaign.scheduled_at > timezone.now()
    ):
        raise CampaignStatusError(
            "The campaign is not scheduled to start yet."
        )


# ==========================================================
# START CAMPAIGN
# ==========================================================

@transaction.atomic
def start_campaign(campaign_id: int):
    validate_delivery_configuration()

    campaign = (
        NewsletterCampaign.objects
        .select_for_update()
        .get(pk=campaign_id)
    )

    # Authorization is required even when resuming
    # an existing SENDING campaign.
    validate_campaign_authorization(campaign)

    if campaign.status == NewsletterCampaign.Status.SENDING:
        return campaign

    validate_campaign(campaign)

    if not campaign.test_sent_at:
        raise CampaignValidationError(
            "A successful test email is required."
        )

    if not campaign.deliveries.filter(
        status=NewsletterDelivery.Status.PENDING,
    ).exists():
        raise CampaignValidationError(
            "No pending recipients are available."
        )

    now = timezone.now()

    campaign.status = NewsletterCampaign.Status.SENDING
    campaign.started_at = now
    campaign.completed_at = None

    campaign.save(
        update_fields=[
            "status",
            "started_at",
            "completed_at",
            "updated_at",
        ]
    )

    logger.info(
        "Newsletter campaign started: "
        "campaign_id=%s audience=%s authorized_by=%s",
        campaign.pk,
        campaign.audience,
        campaign.authorized_by_id,
    )

    return campaign


# ==========================================================
# CHECK SUBSCRIBER ELIGIBILITY
# ==========================================================

def is_subscriber_eligible(
    subscriber,
    campaign,
    delivery,
):
    """
    Verify subscription consent, recipient snapshot,
    campaign language compatibility and current
    audience membership.

    Bilingual campaigns accept both English and
    Kinyarwanda subscribers.
    """

    if subscriber is None:
        return False

    if not subscriber.can_receive_newsletter:
        return False

    if subscriber.pk != delivery.subscriber_id:
        return False

    if not campaign.accepts_language(
        subscriber.language,
    ):
        return False

    if not campaign.accepts_language(
        delivery.language,
    ):
        return False

    if subscriber.language != delivery.language:
        return False

    if subscriber.email != delivery.email:
        return False

    return campaign.get_eligible_subscribers().filter(
        pk=subscriber.pk,
        email=delivery.email,
    ).exists()


# ==========================================================
# FINAL DELIVERY ELIGIBILITY
# ==========================================================

def is_delivery_still_eligible(
    delivery_id: int,
    campaign: NewsletterCampaign,
    delivery: NewsletterDelivery,
):
    """
    Perform the final database eligibility check
    immediately before SMTP submission.

    Verify campaign authorization, scheduling,
    recipient consent and snapshot consistency.
    """

    if not campaign.is_due_for_sending:
        return False

    if not campaign.accepts_language(
        delivery.language,
    ):
        return False

    eligible_subscribers = (
        campaign.get_eligible_subscribers()
        .filter(
            pk=delivery.subscriber_id,
            email=delivery.email,
            language=delivery.language,
        )
        .order_by()
        .values("pk")
    )

    return NewsletterDelivery.objects.filter(
        pk=delivery_id,
        campaign_id=campaign.pk,
        status=NewsletterDelivery.Status.SENDING,

        # Campaign authorization and status.
        campaign__status=NewsletterCampaign.Status.SENDING,
        campaign__authorized_at__isnull=False,
        campaign__authorized_at=campaign.authorized_at,

        # Campaign audience and language.
        campaign__audience=campaign.audience,
        campaign__language=campaign.language,

        # Original recipient snapshot.
        email=delivery.email,
        language=delivery.language,

        # Current audience membership.
        subscriber_id__in=eligible_subscribers,

        # Current subscriber information.
        subscriber__email=delivery.email,
        subscriber__language=delivery.language,
        subscriber__is_active=True,
        subscriber__is_confirmed=True,

    ).filter(
        Q(campaign__scheduled_at__isnull=True)
        |
        Q(campaign__scheduled_at__lte=timezone.now())
    ).exists()


# ==========================================================
# CLAIM DELIVERY
# ==========================================================

@transaction.atomic
def claim_delivery(delivery_id: int):
    validate_delivery_configuration()

    campaign_id = (
        NewsletterDelivery.objects
        .values_list("campaign_id", flat=True)
        .get(pk=delivery_id)
    )

    # Always lock the campaign before the delivery.
    campaign = (
        NewsletterCampaign.objects
        .select_for_update()
        .get(pk=campaign_id)
    )

    delivery = (
        NewsletterDelivery.objects
        .select_for_update()
        .get(
            pk=delivery_id,
            campaign_id=campaign_id,
        )
    )

    if campaign.status != NewsletterCampaign.Status.SENDING:
        return None

    # Never claim a delivery from an unauthorized
    # or future scheduled campaign.
    validate_campaign_authorization(campaign)

    if delivery.status != NewsletterDelivery.Status.PENDING:
        return None

    subscriber = None

    if delivery.subscriber_id:
        subscriber = (
            Subscriber.objects
            .select_for_update()
            .filter(pk=delivery.subscriber_id)
            .first()
        )

    # Verify current consent and audience membership.
    if not is_subscriber_eligible(
        subscriber,
        campaign,
        delivery,
    ):
        delivery.status = NewsletterDelivery.Status.SKIPPED

        delivery.error_message = (
            "Subscriber is no longer eligible "
            "for the selected campaign audience."
        )

        delivery.save(
            update_fields=[
                "status",
                "error_message",
                "updated_at",
            ]
        )

        logger.info(
            "Newsletter delivery skipped: "
            "campaign_id=%s delivery_id=%s",
            campaign.pk,
            delivery.pk,
        )

        return None

    delivery.status = NewsletterDelivery.Status.SENDING
    delivery.attempt_count += 1
    delivery.last_attempt_at = timezone.now()
    delivery.error_message = ""

    delivery.save(
        update_fields=[
            "status",
            "attempt_count",
            "last_attempt_at",
            "error_message",
            "updated_at",
        ]
    )

    return delivery


# ==========================================================
# UPDATE DELIVERY RESULT
# ==========================================================

@transaction.atomic
def update_delivery_result(
    delivery_id: int,
    status: str,
    *,
    error_message: str = "",
):
    allowed_statuses = {
        NewsletterDelivery.Status.SENT,
        NewsletterDelivery.Status.FAILED,
        NewsletterDelivery.Status.SKIPPED,
        NewsletterDelivery.Status.UNCERTAIN,
    }

    if status not in allowed_statuses:
        raise DeliveryError(
            "Invalid delivery result status."
        )

    delivery = (
        NewsletterDelivery.objects
        .select_for_update()
        .get(pk=delivery_id)
    )

    if delivery.status != NewsletterDelivery.Status.SENDING:
        return delivery

    delivery.status = status
    delivery.error_message = error_message[:2000]

    if status == NewsletterDelivery.Status.SENT:
        delivery.sent_at = timezone.now()
    else:
        delivery.sent_at = None

    delivery.save(
        update_fields=[
            "status",
            "error_message",
            "sent_at",
            "updated_at",
        ]
    )

    return delivery


# ==========================================================
# RELEASE UNSUBMITTED DELIVERY
# ==========================================================

@transaction.atomic
def release_unsubmitted_delivery(
    delivery_id: int,
    *,
    reason: str = "",
):
    """
    Return a claimed delivery to PENDING only when
    SMTP submission has definitely not started.

    Never use this function after message.send().
    """

    delivery = (
        NewsletterDelivery.objects
        .select_for_update()
        .get(pk=delivery_id)
    )

    if delivery.status != NewsletterDelivery.Status.SENDING:
        return delivery

    delivery.status = NewsletterDelivery.Status.PENDING
    delivery.error_message = reason[:2000]

    delivery.save(
        update_fields=[
            "status",
            "error_message",
            "updated_at",
        ]
    )

    logger.info(
        "Unsubmitted newsletter delivery released: "
        "delivery_id=%s",
        delivery.pk,
    )

    return delivery


# ==========================================================
# SEND INDIVIDUAL DELIVERY
# ==========================================================

def send_delivery(delivery_id: int):
    validate_delivery_configuration()

    delivery = claim_delivery(delivery_id)

    if delivery is None:
        return None

    # Reload campaign and subscriber before sending.
    delivery = (
        NewsletterDelivery.objects
        .select_related(
            "campaign",
            "subscriber",
        )
        .get(pk=delivery_id)
    )

    campaign = delivery.campaign
    subscriber = delivery.subscriber

    if delivery.status != NewsletterDelivery.Status.SENDING:
        return delivery

    # Recheck campaign authorization before preparing
    # the message.
    try:
        validate_campaign_authorization(campaign)

    except CampaignStatusError as exc:
        release_unsubmitted_delivery(
            delivery_id,
            reason=str(exc),
        )
        raise

    # Recheck consent and audience membership.
    if (
        campaign.status != NewsletterCampaign.Status.SENDING
        or not is_subscriber_eligible(
            subscriber,
            campaign,
            delivery,
        )
    ):
        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.SKIPPED,
            error_message=(
                "Subscriber or campaign is no longer eligible."
            ),
        )

    # Build the message before contacting the provider.
    try:
        message = build_campaign_message(
            campaign=campaign,
            recipient_email=delivery.email,
            subscriber=subscriber,
            is_test=False,
        )

    except CampaignValidationError as exc:

        if not is_delivery_still_eligible(
            delivery_id,
            campaign,
            delivery,
        ):
            return update_delivery_result(
                delivery_id,
                NewsletterDelivery.Status.SKIPPED,
                error_message=(
                    "Subscriber is no longer eligible "
                    "for the selected campaign audience."
                ),
            )

        logger.warning(
            "Newsletter message validation failed: "
            "delivery_id=%s error=%s",
            delivery_id,
            str(exc),
        )

        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.FAILED,
            error_message=(
                f"Message validation failed: {str(exc)}"
            ),
        )

    except Exception as exc:
        logger.exception(
            "Newsletter message preparation failed: "
            "delivery_id=%s",
            delivery_id,
        )

        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.FAILED,
            error_message=(
                f"Message preparation failed: "
                f"{type(exc).__name__}"
            ),
        )

    # Recheck the global sending switch and configuration
    # before submitting the message.
    try:
        validate_delivery_configuration()

    except CampaignError as exc:
        release_unsubmitted_delivery(
            delivery_id,
            reason=str(exc),
        )
        raise

    # Final database eligibility check.
    #
    # Recheck:
    # - Campaign authorization
    # - Scheduled sending date
    # - Campaign and delivery status
    # - Subscription consent
    # - Subscriber email and language
    # - Recipient snapshot consistency
    # - Current audience membership

    if not is_delivery_still_eligible(
        delivery_id,
        campaign,
        delivery,
    ):
        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.SKIPPED,
            error_message=(
                "Subscription, audience, authorization "
                "or delivery is no longer eligible."
            ),
        )

    # ==================================================
    # SMTP SUBMISSION
    # ==================================================
    #
    # From this point onward, the delivery must never
    # automatically return to PENDING.
    #
    # The provider may accept the message even when
    # the client receives an exception.

    try:
        sent_count = message.send(
            fail_silently=False,
        )

    except Exception as exc:
        logger.warning(
            "Newsletter delivery result uncertain: "
            "delivery_id=%s error_type=%s",
            delivery_id,
            type(exc).__name__,
        )

        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.UNCERTAIN,
            error_message=(
                f"SMTP submission result uncertain: "
                f"{type(exc).__name__}"
            ),
        )

    if sent_count != 1:
        return update_delivery_result(
            delivery_id,
            NewsletterDelivery.Status.UNCERTAIN,
            error_message=(
                "Email backend did not confirm submission."
            ),
        )

    logger.info(
        "Newsletter accepted by email backend: "
        "campaign_id=%s delivery_id=%s",
        campaign.pk,
        delivery_id,
    )

    return update_delivery_result(
        delivery_id,
        NewsletterDelivery.Status.SENT,
    )


# ==========================================================
# FINALIZE CAMPAIGN
# ==========================================================

@transaction.atomic
def finalize_campaign(campaign_id: int):
    campaign = (
        NewsletterCampaign.objects
        .select_for_update()
        .get(pk=campaign_id)
    )

    if campaign.status != NewsletterCampaign.Status.SENDING:
        return campaign

    statistics = dict(
        campaign.deliveries
        .order_by()
        .values("status")
        .annotate(total=Count("pk"))
        .values_list("status", "total")
    )

    pending = statistics.get(
        NewsletterDelivery.Status.PENDING,
        0,
    )

    sending = statistics.get(
        NewsletterDelivery.Status.SENDING,
        0,
    )

    sent = statistics.get(
        NewsletterDelivery.Status.SENT,
        0,
    )

    failed = statistics.get(
        NewsletterDelivery.Status.FAILED,
        0,
    )

    uncertain = statistics.get(
        NewsletterDelivery.Status.UNCERTAIN,
        0,
    )

    skipped = statistics.get(
        NewsletterDelivery.Status.SKIPPED,
        0,
    )

    # Campaign is still being processed.
    if pending or sending:
        return campaign

    if sent > 0 and failed == 0 and uncertain == 0:
        campaign.status = NewsletterCampaign.Status.SENT

    elif sent > 0:
        campaign.status = NewsletterCampaign.Status.PARTIAL

    elif uncertain > 0:
        campaign.status = NewsletterCampaign.Status.PARTIAL

    elif skipped > 0 and failed == 0:
        campaign.status = NewsletterCampaign.Status.CANCELED

    else:
        campaign.status = NewsletterCampaign.Status.FAILED

    campaign.completed_at = timezone.now()

    campaign.save(
        update_fields=[
            "status",
            "completed_at",
            "updated_at",
        ]
    )

    logger.info(
        "Newsletter campaign finalized: "
        "campaign_id=%s audience=%s status=%s "
        "sent=%s failed=%s skipped=%s uncertain=%s",
        campaign.pk,
        campaign.audience,
        campaign.status,
        sent,
        failed,
        skipped,
        uncertain,
    )

    return campaign


# ==========================================================
# RECOVERY TIMEOUT
# ==========================================================

def get_recovery_timeout_minutes():
    value = getattr(
        settings,
        "NEWSLETTER_STALE_DELIVERY_MINUTES",
        30,
    )

    try:
        value = int(value)

    except (TypeError, ValueError) as exc:
        raise DeliveryConfigurationError(
            "Invalid newsletter recovery timeout."
        ) from exc

    if value < 1:
        raise DeliveryConfigurationError(
            "Newsletter recovery timeout must be positive."
        )

    return value


# ==========================================================
# FIND STALE DELIVERIES
# ==========================================================

def get_stale_deliveries(
    *,
    campaign_id: int | None = None,
):
    timeout_minutes = get_recovery_timeout_minutes()

    cutoff = timezone.now() - timedelta(
        minutes=timeout_minutes,
    )

    queryset = NewsletterDelivery.objects.filter(
        status=NewsletterDelivery.Status.SENDING,
        campaign__status=NewsletterCampaign.Status.SENDING,
    ).filter(
        Q(last_attempt_at__lte=cutoff)
        |
        Q(
            last_attempt_at__isnull=True,
            updated_at__lte=cutoff,
        )
    )

    if campaign_id is not None:
        queryset = queryset.filter(
            campaign_id=campaign_id,
        )

    return queryset.order_by("pk")


# ==========================================================
# RECOVER STALE DELIVERIES
# ==========================================================

def recover_stale_deliveries(
    *,
    campaign_id: int | None = None,
    dry_run: bool = True,
    workers_stopped: bool = False,
):
    """
    Recover interrupted newsletter deliveries.

    All newsletter sending processes must be stopped
    before executing an actual recovery.

    Recovered deliveries become UNCERTAIN and are
    never automatically returned to PENDING.
    """

    if not dry_run and not workers_stopped:
        raise DeliveryError(
            "Stop all newsletter sending workers "
            "before recovering interrupted deliveries."
        )

    stale_deliveries = get_stale_deliveries(
        campaign_id=campaign_id,
    )

    if dry_run:
        affected_campaigns = list(
            stale_deliveries
            .order_by("campaign_id")
            .values_list("campaign_id", flat=True)
            .distinct()
        )

        return {
            "dry_run": True,
            "stale_count": stale_deliveries.count(),
            "recovered_count": 0,
            "campaign_ids": affected_campaigns,
        }

    candidate_ids = list(
        stale_deliveries.values_list(
            "pk",
            "campaign_id",
        )
    )

    recovered_count = 0
    affected_campaigns = set()

    for delivery_id, current_campaign_id in candidate_ids:

        with transaction.atomic():

            campaign = (
                NewsletterCampaign.objects
                .select_for_update()
                .filter(pk=current_campaign_id)
                .first()
            )

            if campaign is None:
                continue

            if (
                campaign.status
                != NewsletterCampaign.Status.SENDING
            ):
                continue

            delivery = (
                NewsletterDelivery.objects
                .select_for_update()
                .filter(
                    pk=delivery_id,
                    campaign_id=current_campaign_id,
                )
                .first()
            )

            if delivery is None:
                continue

            if (
                delivery.status
                != NewsletterDelivery.Status.SENDING
            ):
                continue

            cutoff = timezone.now() - timedelta(
                minutes=get_recovery_timeout_minutes(),
            )

            last_activity = (
                delivery.last_attempt_at
                or delivery.updated_at
            )

            if last_activity > cutoff:
                continue

            # Never automatically resend an interrupted email.
            delivery.status = (
                NewsletterDelivery.Status.UNCERTAIN
            )

            delivery.error_message = (
                "Interrupted delivery recovered. "
                "SMTP submission result is unknown. "
                "Manual verification is required."
            )

            delivery.sent_at = None

            delivery.save(
                update_fields=[
                    "status",
                    "error_message",
                    "sent_at",
                    "updated_at",
                ]
            )

            recovered_count += 1

            affected_campaigns.add(
                current_campaign_id,
            )

            logger.warning(
                "Interrupted newsletter delivery recovered: "
                "campaign_id=%s delivery_id=%s",
                current_campaign_id,
                delivery_id,
            )

    for affected_campaign_id in sorted(
        affected_campaigns,
    ):
        finalize_campaign(
            affected_campaign_id,
        )

    return {
        "dry_run": False,
        "stale_count": len(candidate_ids),
        "recovered_count": recovered_count,
        "campaign_ids": sorted(
            affected_campaigns,
        ),
    }


# ==========================================================
# PROCESS CAMPAIGN
# ==========================================================

def process_campaign(
    campaign_id: int,
    *,
    batch_size: int = 100,
):
    if (
        isinstance(batch_size, bool)
        or not isinstance(batch_size, int)
        or batch_size < 1
    ):
        raise DeliveryError(
            "Batch size must be a positive integer."
        )

    validate_delivery_configuration()

    # Allow repeated task execution without processing
    # campaigns that have already finished.
    campaign = NewsletterCampaign.objects.get(
        pk=campaign_id,
    )

    if campaign.is_finished:
        return campaign

    campaign = start_campaign(campaign_id)

    delivery_ids = list(
        campaign.deliveries.filter(
            status=NewsletterDelivery.Status.PENDING,
        )
        .order_by("pk")
        .values_list("pk", flat=True)[:batch_size]
    )

    for delivery_id in delivery_ids:

        # Stop processing when sending is disabled.
        validate_delivery_configuration()

        send_delivery(delivery_id)

    return finalize_campaign(campaign_id)
