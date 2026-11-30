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


logger = logging.getLogger(__name__)


class Command(BaseCommand):

    help = (
        "Process ready and ongoing newsletter campaigns "
        "or recover interrupted deliveries."
    )

    # ======================================================
    # ARGUMENTS
    # ======================================================

    def add_arguments(self, parser):

        parser.add_argument(
            "--campaign-id",
            type=int,
            default=None,
            help="Process a specific newsletter campaign.",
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
            help="Confirm that all newsletter sending workers are stopped.",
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

        if workers_stopped and not recover_stale:
            raise CommandError(
                "--workers-stopped requires --recover-stale."
            )

        # Recovery mode is completely separate from sending.
        if recover_stale:

            self.handle_recovery(
                campaign_id=campaign_id,
                dry_run=dry_run,
                workers_stopped=workers_stopped,
            )

            return

        # Standard newsletter processing.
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

        now = timezone.now()

        campaigns = NewsletterCampaign.objects.filter(

            Q(
                status=NewsletterCampaign.Status.SENDING
            )

            |

            (
                Q(
                    status=NewsletterCampaign.Status.READY
                )

                &

                (
                    Q(scheduled_at__isnull=True)

                    |

                    Q(scheduled_at__lte=now)
                )
            )
        )

        if campaign_id is not None:

            campaigns = campaigns.filter(
                pk=campaign_id,
            )

        campaigns = list(
            campaigns.order_by(
                "created_at",
                "pk",
            )[:max_campaigns]
        )

        if not campaigns:

            self.stdout.write(
                self.style.WARNING(
                    "No eligible newsletter campaigns found."
                )
            )

            return

        self.stdout.write(
            f"Eligible campaigns: {len(campaigns)}"
        )

        # ==================================================
        # DRY RUN
        # ==================================================

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no emails will be sent."
                )
            )

            for campaign in campaigns:

                self.stdout.write(
                    f"Campaign #{campaign.pk} | "
                    f"{campaign.title} | "
                    f"Status: {campaign.get_status_display()} | "
                    f"Pending: {campaign.pending_count}"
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

        processed_count = 0
        error_count = 0

        # ==================================================
        # PROCESS CAMPAIGNS
        # ==================================================

        for campaign in campaigns:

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