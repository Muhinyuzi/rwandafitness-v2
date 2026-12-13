import logging

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from contests.models import Contest
from contests.services.closure import close_contest


logger = logging.getLogger(__name__)


class Command(BaseCommand):

    help = (
        "Automatically closes published contests "
        "whose end date has been reached."
    )

    # =====================================================
    # COMMAND ARGUMENTS
    # =====================================================

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=(
                "Display expired contests without "
                "modifying the database."
            ),
        )

    # =====================================================
    # COMMAND HANDLER
    # =====================================================

    def handle(self, *args, **options):

        dry_run = options["dry_run"]

        now = timezone.now()

        # -------------------------------------------------
        # FIND EXPIRED CONTESTS
        # -------------------------------------------------

        expired_contests = list(
            Contest.objects.filter(
                status=Contest.Status.PUBLISHED,
                ends_at__lte=now,
            )
            .order_by(
                "ends_at",
                "id",
            )
            .values(
                "id",
                "slug",
                "ends_at",
            )
        )

        total = len(expired_contests)

        self.stdout.write(
            f"Expired contests found: {total}"
        )

        if not expired_contests:

            self.stdout.write(
                self.style.SUCCESS(
                    "No expired contests to close."
                )
            )

            return

        # -------------------------------------------------
        # DRY RUN
        # -------------------------------------------------

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no database changes."
                )
            )

            for contest in expired_contests:

                self.stdout.write(
                    f"Would close: {contest['slug']} "
                    f"(ID: {contest['id']}, "
                    f"ended: {contest['ends_at']})"
                )

            return

        # -------------------------------------------------
        # PROCESS CONTESTS
        # -------------------------------------------------

        processed_count = 0
        failed_count = 0

        for contest_data in expired_contests:

            contest_id = contest_data["id"]

            try:

                contest = close_contest(
                    contest_id=contest_id,
                )

                processed_count += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Contest closed or already closed: "
                        f"{contest.slug}"
                    )
                )

                logger.info(
                    "Contest closure processed: "
                    "contest_id=%s slug=%s",
                    contest.pk,
                    contest.slug,
                )

            except ValidationError as exc:

                failed_count += 1

                self.stderr.write(
                    self.style.ERROR(
                        f"Unable to close contest "
                        f"{contest_id}: "
                        f"{'; '.join(exc.messages)}"
                    )
                )

                logger.warning(
                    "Contest closure rejected: "
                    "contest_id=%s errors=%s",
                    contest_id,
                    exc.messages,
                )

            except Exception:

                failed_count += 1

                logger.exception(
                    "Unexpected contest closure error: "
                    "contest_id=%s",
                    contest_id,
                )

                self.stderr.write(
                    self.style.ERROR(
                        f"Unexpected error while closing "
                        f"contest {contest_id}."
                    )
                )

        # -------------------------------------------------
        # EXECUTION SUMMARY
        # -------------------------------------------------

        self.stdout.write(
            "\nContest closure summary:"
        )

        self.stdout.write(
            f"Found: {total}"
        )

        self.stdout.write(
            f"Successfully processed: {processed_count}"
        )

        self.stdout.write(
            f"Failed: {failed_count}"
        )

        if failed_count:

            raise CommandError(
                f"{failed_count} contest closure(s) failed."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Contest closure completed successfully."
            )
        )