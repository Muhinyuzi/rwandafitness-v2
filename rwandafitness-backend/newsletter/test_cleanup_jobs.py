from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from newsletter.management.commands.cleanup_newsletter_jobs import (
    Command,
)


COMMAND_PATH = (
    "newsletter.management.commands.cleanup_newsletter_jobs"
)


class CleanupNewsletterJobsTests(SimpleTestCase):

    def run_cleanup(self, **options):
        output = StringIO()

        call_command(
            "cleanup_newsletter_jobs",
            stdout=output,
            **options,
        )

        return output.getvalue()

    def test_invalid_retention(self):
        for days in (0, -1):
            with self.subTest(days=days):
                with self.assertRaises(CommandError):
                    self.run_cleanup(days=days)

    @patch(f"{COMMAND_PATH}.async_to_sync")
    @patch.object(Command, "count_eligible_jobs")
    def test_dry_run_does_not_delete(
        self,
        mock_count,
        mock_async_to_sync,
    ):
        mock_count.return_value = 5

        output = self.run_cleanup(dry_run=True)

        mock_count.assert_called_once_with(168)
        mock_async_to_sync.assert_not_called()

        self.assertIn("Eligible jobs: 5", output)
        self.assertIn("DRY RUN", output)

    @patch(f"{COMMAND_PATH}.async_to_sync")
    @patch.object(Command, "count_eligible_jobs")
    def test_no_eligible_jobs(
        self,
        mock_count,
        mock_async_to_sync,
    ):
        mock_count.return_value = 0

        output = self.run_cleanup()

        mock_async_to_sync.assert_not_called()

        self.assertIn("No eligible jobs to delete", output)

    @patch(f"{COMMAND_PATH}.async_to_sync")
    @patch.object(Command, "count_eligible_jobs")
    def test_native_cleanup(
        self,
        mock_count,
        mock_async_to_sync,
    ):
        mock_count.side_effect = [2, 0]

        output = self.run_cleanup()

        mock_async_to_sync.return_value.assert_called_once_with(
            nb_hours=168,
            queue="newsletter",
            include_failed=False,
            include_cancelled=False,
            include_aborted=False,
        )

        self.assertEqual(mock_count.call_count, 2)

        self.assertIn(
            "Eligible jobs before cleanup: 2",
            output,
        )

        self.assertIn(
            "Eligible jobs after cleanup: 0",
            output,
        )

    @patch(f"{COMMAND_PATH}.async_to_sync")
    @patch.object(Command, "count_eligible_jobs")
    def test_custom_retention(
        self,
        mock_count,
        mock_async_to_sync,
    ):
        mock_count.return_value = 0

        self.run_cleanup(days=30)

        mock_count.assert_called_once_with(720)
        mock_async_to_sync.assert_not_called()

    @patch(f"{COMMAND_PATH}.async_to_sync")
    @patch.object(Command, "count_eligible_jobs")
    def test_cleanup_failure(
        self,
        mock_count,
        mock_async_to_sync,
    ):
        mock_count.return_value = 2

        mock_async_to_sync.return_value.side_effect = (
            RuntimeError("Simulated cleanup failure")
        )

        with self.assertLogs(COMMAND_PATH, level="ERROR"):
            with self.assertRaisesMessage(
                CommandError,
                "Simulated cleanup failure",
            ):
                self.run_cleanup()