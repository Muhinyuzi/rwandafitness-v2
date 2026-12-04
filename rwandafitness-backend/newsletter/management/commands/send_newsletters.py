
from __future__ import annotations

import logging

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone

from newsletter.models import NewsletterCampaign

from newsletter.campaign_services import CampaignError

from newsletter.delivery_services import (
    process_campaign,
    validate_delivery_configuration,
    recover_stale_deliveries,
)

from newsletter.tasks import get_dispatchable_campaigns


logger = logging.getLogger(__name__)


class Command(BaseCommand):

    help = (
        "Manually process authorized newsletter campaigns "
        "or recover interrupted deliveries. "
        "All newsletter workers must be stopped "
        "before executing a non-dry-run operation."
    )

    # ======================================================
    # ARGUMENTS
    # ======================================================

    def add_arguments(self, parser):

        parser.add_argument(
            "--campaign-id",
            type=int,
            default=None,
            help="Process a specific authorized newsletter campaign.",
        )

        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Maximum recipients processed per campaign.",
        )

        parser.add_argument(
            "--max-campaigns",
            type=int,
            default=10,
            help="Maximum campaigns processed per execution.",
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Display results without sending or modifying data.",
        )

        parser.add_argument(
            "--recover-stale",
            action="store_true",
            help="Recover interrupted newsletter deliveries.",
        )

        parser.add_argument(
            "--workers-stopped",
            action="store_true",
            help=(
                "Confirm that all newsletter sending workers "
                "and other manual sending processes are stopped."
            ),
        )

    # ======================================================
    # MAIN HANDLER
    # ======================================================

    def handle(self, *args, **options):

        campaign_id = options["campaign_id"]
        batch_size = options["batch_size"]
        max_campaigns = options["max_campaigns"]
        dry_run = options["dry_run"]
        recover_stale = options["recover_stale"]
        workers_stopped = options["workers_stopped"]

        if campaign_id is not None and campaign_id < 1:
            raise CommandError(
                "Campaign ID must be greater than zero."
            )

        if batch_size < 1:
            raise CommandError(
                "Batch size must be greater than zero."
            )

        if max_campaigns < 1:
            raise CommandError(
                "Max campaigns must be greater than zero."
            )

        # Manual operations must not run concurrently
        # with Procrastinate newsletter workers.
        if not dry_run and not workers_stopped:
            raise CommandError(
                "Stop all newsletter sending workers "
                "and other manual sending processes first, "
                "then provide --workers-stopped."
            )

        # Recovery mode is completely separate from sending.
        if recover_stale:

            self.handle_recovery(
                campaign_id=campaign_id,
                dry_run=dry_run,
                workers_stopped=workers_stopped,
            )

            return

        # Standard manual newsletter processing.
        self.handle_sending(
            campaign_id=campaign_id,
            batch_size=batch_size,
            max_campaigns=max_campaigns,
            dry_run=dry_run,
        )

    # ======================================================
    # RECOVERY MODE
    # ======================================================

    def handle_recovery(
        self,
        *,
        campaign_id: int | None,
        dry_run: bool,
        workers_stopped: bool,
    ):

        self.stdout.write(
            self.style.WARNING(
                "NEWSLETTER RECOVERY MODE"
            )
        )

        self.stdout.write(
            "No emails will be sent."
        )

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no database changes will be made."
                )
            )

        elif not workers_stopped:

            raise CommandError(
                "Stop all newsletter sending workers first "
                "and provide --workers-stopped."
            )

        try:

            result = recover_stale_deliveries(
                campaign_id=campaign_id,
                dry_run=dry_run,
                workers_stopped=workers_stopped,
            )

        except CampaignError as exc:

            raise CommandError(
                str(exc)
            ) from exc

        except Exception as exc:

            logger.exception(
                "Newsletter recovery failed."
            )

            raise CommandError(
                "Unexpected newsletter recovery error."
            ) from exc

        self.stdout.write("-" * 50)

        self.stdout.write(
            f"Stale deliveries: {result['stale_count']}"
        )

        self.stdout.write(
            f"Recovered deliveries: {result['recovered_count']}"
        )

        campaign_ids = result["campaign_ids"]

        if campaign_ids:

            campaign_ids_text = ", ".join(
                str(pk) for pk in campaign_ids
            )

            self.stdout.write(
                f"Affected campaigns: {campaign_ids_text}"
            )

        else:

            self.stdout.write(
                "Affected campaigns: None"
            )

        self.stdout.write("-" * 50)

        if dry_run:

            self.stdout.write(
                self.style.SUCCESS(
                    "Recovery simulation completed."
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "Newsletter recovery completed."
                )
            )

    # ======================================================
    # DISPLAY CAMPAIGN INFORMATION
    # ======================================================

    def display_campaign(
        self,
        campaign: NewsletterCampaign,
    ):

        self.stdout.write(
            f"Campaign #{campaign.pk} | "
            f"{campaign.title}"
        )

        self.stdout.write(
            f"Status: {campaign.get_status_display()}"
        )

        self.stdout.write(
            f"Authorized: "
            f"{'Yes' if campaign.is_authorized else 'No'}"
        )

        if campaign.authorized_at:

            authorized_at = timezone.localtime(
                campaign.authorized_at,
            )

            self.stdout.write(
                "Authorized at: "
                f"{authorized_at:%Y-%m-%d %H:%M:%S %Z}"
            )

        if campaign.authorized_by_id:

            self.stdout.write(
                f"Authorized by user ID: "
                f"{campaign.authorized_by_id}"
            )

        if campaign.scheduled_at:

            scheduled_at = timezone.localtime(
                campaign.scheduled_at,
            )

            self.stdout.write(
                "Scheduled at: "
                f"{scheduled_at:%Y-%m-%d %H:%M:%S %Z}"
            )

        else:

            self.stdout.write(
                "Scheduled at: Immediate"
            )

        self.stdout.write(
            f"Pending: {campaign.pending_count}"
        )

    # ======================================================
    # EXPLAIN INELIGIBLE CAMPAIGN
    # ======================================================

    def explain_ineligible_campaign(
        self,
        campaign_id: int,
    ):

        campaign = (
            NewsletterCampaign.objects
            .filter(pk=campaign_id)
            .first()
        )

        if campaign is None:

            raise CommandError(
                f"Campaign #{campaign_id} does not exist."
            )

        self.display_campaign(campaign)

        if not campaign.is_authorized:

            self.stdout.write(
                self.style.WARNING(
                    "Campaign sending has not been authorized."
                )
            )

        elif campaign.is_finished:

            self.stdout.write(
                self.style.WARNING(
                    "This campaign has already finished."
                )
            )

        elif campaign.status not in [
            NewsletterCampaign.Status.QUEUED,
            NewsletterCampaign.Status.SENDING,
        ]:

            self.stdout.write(
                self.style.WARNING(
                    "Campaign status does not allow processing."
                )
            )

        elif (
            campaign.scheduled_at
            and campaign.scheduled_at > timezone.now()
        ):

            self.stdout.write(
                self.style.WARNING(
                    "The campaign is not scheduled to start yet."
                )
            )

        else:

            self.stdout.write(
                self.style.WARNING(
                    "No dispatchable deliveries are available. "
                    "Check pending and interrupted deliveries."
                )
            )

    # ======================================================
    # STANDARD SENDING MODE
    # ======================================================

    def handle_sending(
        self,
        *,
        campaign_id: int | None,
        batch_size: int,
        max_campaigns: int,
        dry_run: bool,
    ):

        # Reuse the same campaign selection rules
        # as the Procrastinate dispatcher.
        campaigns = get_dispatchable_campaigns()

        if campaign_id is not None:

            campaigns = campaigns.filter(
                pk=campaign_id,
            )

        campaigns = list(
            campaigns[:max_campaigns]
        )

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no emails will be sent "
                    "and no database changes will be made."
                )
            )

        if not campaigns:

            self.stdout.write(
                self.style.WARNING(
                    "No eligible newsletter campaigns found."
                )
            )

            if campaign_id is not None:

                self.explain_ineligible_campaign(
                    campaign_id,
                )

            return

        self.stdout.write(
            f"Eligible campaigns: {len(campaigns)}"
        )

        # ==================================================
        # DRY RUN
        # ==================================================

        if dry_run:

            for campaign in campaigns:

                self.stdout.write("-" * 50)

                self.display_campaign(campaign)

                recipients_to_process = min(
                    campaign.pending_count,
                    batch_size,
                )

                self.stdout.write(
                    "Recipients in this batch: "
                    f"{recipients_to_process}"
                )

            self.stdout.write("-" * 50)

            self.stdout.write(
                self.style.SUCCESS(
                    "Newsletter simulation completed."
                )
            )

            return

        # ==================================================
        # VALIDATE CONFIGURATION
        # ==================================================

        try:

            validate_delivery_configuration()

        except CampaignError as exc:

            raise CommandError(
                str(exc)
            ) from exc

        self.stdout.write(
            self.style.WARNING(
                "MANUAL NEWSLETTER PROCESSING MODE"
            )
        )

        processed_count = 0
        error_count = 0

        # ==================================================
        # PROCESS CAMPAIGNS
        # ==================================================

        for campaign in campaigns:

            self.stdout.write("-" * 50)

            self.stdout.write(
                f"Processing campaign #{campaign.pk}: "
                f"{campaign.title}"
            )

            try:

                result = process_campaign(
                    campaign_id=campaign.pk,
                    batch_size=batch_size,
                )

            except CampaignError as exc:

                error_count += 1

                self.stderr.write(
                    self.style.ERROR(
                        f"Campaign #{campaign.pk}: {exc}"
                    )
                )

                continue

            except Exception:

                error_count += 1

                logger.exception(
                    "Unexpected newsletter processing error: "
                    "campaign_id=%s",
                    campaign.pk,
                )

                self.stderr.write(
                    self.style.ERROR(
                        "Unexpected error processing "
                        f"campaign #{campaign.pk}."
                    )
                )

                continue

            processed_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"Campaign #{result.pk} processed."
                )
            )

            self.stdout.write(
                f"Status: {result.get_status_display()}"
            )

            self.stdout.write(
                f"Sent: {result.sent_count}"
            )

            self.stdout.write(
                f"Failed: {result.failed_count}"
            )

            self.stdout.write(
                f"Pending: {result.pending_count}"
            )

            self.stdout.write(
                f"Skipped: {result.skipped_count}"
            )

            self.stdout.write(
                f"Uncertain: {result.uncertain_count}"
            )

            if result.pending_count:

                self.stdout.write(
                    self.style.WARNING(
                        "Pending deliveries remain. "
                        "Run another manual batch or resume "
                        "the Procrastinate worker."
                    )
                )

        # ==================================================
        # SUMMARY
        # ==================================================

        self.stdout.write("-" * 50)

        self.stdout.write(
            f"Campaigns processed: {processed_count}"
        )

        self.stdout.write(
            f"Processing errors: {error_count}"
        )

        if error_count:

            raise CommandError(
                "Some newsletter campaigns could not be processed."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Newsletter processing completed."
            )
        )
