from __future__ import annotations

import logging

from asgiref.sync import async_to_sync
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from procrastinate.contrib.django import app


logger = logging.getLogger(__name__)

NEWSLETTER_QUEUE = "newsletter"
DEFAULT_RETENTION_DAYS = 7


class Command(BaseCommand):
    help = (
        "Clean up old successful Procrastinate newsletter jobs "
        "without affecting newsletter campaigns or deliveries."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=DEFAULT_RETENTION_DAYS,
            help="Retention period in days (default: 7).",
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Display eligible jobs without deleting anything.",
        )

    def count_eligible_jobs(self, nb_hours: int) -> int:
        """
        Count jobs using the same eligibility criteria as
        Procrastinate's native delete_old_jobs method.
        """

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM procrastinate_jobs job
                WHERE job.status = 'succeeded'
                  AND job.queue_name = %s
                  AND EXISTS (
                      SELECT 1
                      FROM procrastinate_events event
                      WHERE event.job_id = job.id
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM procrastinate_events event
                      WHERE event.job_id = job.id
                        AND event.at >= NOW()
                            - (%s || 'HOUR')::INTERVAL
                  )
                """,
                [NEWSLETTER_QUEUE, nb_hours],
            )

            return cursor.fetchone()[0]

    def handle(self, *args, **options):
        days = options["days"]
        dry_run = options["dry_run"]

        # =====================================================
        # VALIDATION
        # =====================================================

        if days < 1:
            raise CommandError(
                "Retention period must be at least one day."
            )

        if connection.vendor != "postgresql":
            raise CommandError(
                "Newsletter job cleanup requires PostgreSQL."
            )

        nb_hours = days * 24

        # =====================================================
        # CONFIGURATION
        # =====================================================

        self.stdout.write("NEWSLETTER JOB CLEANUP")
        self.stdout.write("-" * 50)

        self.stdout.write(
            f"Database: {connection.settings_dict['NAME']}"
        )
        self.stdout.write(f"Queue: {NEWSLETTER_QUEUE}")
        self.stdout.write(f"Retention: {days} day(s)")
        self.stdout.write(f"Retention hours: {nb_hours}")
        self.stdout.write("Eligible status: succeeded")

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no database changes will be made."
                )
            )

        self.stdout.write("-" * 50)

        # =====================================================
        # COUNT ELIGIBLE JOBS
        # =====================================================

        eligible_before = self.count_eligible_jobs(nb_hours)

        self.stdout.write(
            f"Eligible jobs: {eligible_before}"
        )

        # =====================================================
        # DRY RUN
        # =====================================================

        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    "Cleanup simulation completed."
                )
            )
            return

        # =====================================================
        # NOTHING TO DELETE
        # =====================================================

        if eligible_before == 0:
            self.stdout.write(
                self.style.SUCCESS(
                    "No eligible jobs to delete."
                )
            )
            return

        # =====================================================
        # NATIVE PROCRASTINATE CLEANUP
        # =====================================================

        try:
            async_to_sync(app.job_manager.delete_old_jobs)(
                nb_hours=nb_hours,
                queue=NEWSLETTER_QUEUE,
                include_failed=False,
                include_cancelled=False,
                include_aborted=False,
            )

        except Exception as exc:
            logger.exception(
                "Newsletter job cleanup failed."
            )

            raise CommandError(
                f"Newsletter job cleanup failed: {exc}"
            ) from exc

        # =====================================================
        # VERIFY RESULTS
        # =====================================================

        eligible_after = self.count_eligible_jobs(nb_hours)

        logger.info(
            "Newsletter job cleanup completed: "
            "queue=%s retention_days=%s "
            "eligible_before=%s eligible_after=%s",
            NEWSLETTER_QUEUE,
            days,
            eligible_before,
            eligible_after,
        )

        self.stdout.write("-" * 50)

        self.stdout.write(
            f"Eligible jobs before cleanup: {eligible_before}"
        )

        self.stdout.write(
            f"Eligible jobs after cleanup: {eligible_after}"
        )

        self.stdout.write("-" * 50)

        self.stdout.write(
            self.style.SUCCESS(
                "Newsletter job cleanup completed."
            )
        )