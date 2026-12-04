from __future__ import annotations

from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone
from django.urls import reverse

from .forms import NewsletterCampaignForm, SendNowForm, ScheduleCampaignForm

from .models import (
    Subscriber,
    NewsletterCampaign,
    NewsletterDelivery,
)

from .campaign_services import (
    authorize_campaign,
    CampaignStatusError,
    CampaignValidationError,
    prepare_campaign,
    send_test_email,
)

from .delivery_services import (
    DeliveryError,
    DeliveryConfigurationError,
    start_campaign,
    claim_delivery,
    send_delivery,
    finalize_campaign,
    process_campaign,
    recover_stale_deliveries,
)


# ==========================================================
# TEST CONFIGURATION
# ==========================================================

@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="RwandaFitness <noreply@example.com>",
    FRONTEND_URL="https://rwandafitness.example.com",
    NEWSLETTER_FROM_EMAIL="RwandaFitness <newsletter@example.com>",
    NEWSLETTER_CONTACT_EMAIL="contact@example.com",
    NEWSLETTER_COMPANY_ADDRESS="Test address, Québec, Canada",
    NEWSLETTER_LOGO_URL=(
        "https://rwandafitness.example.com/logo.png"
    ),
    NEWSLETTER_MEDIA_BASE_URL=(
        "https://rwandafitness.example.com"
    ),
    NEWSLETTER_SENDING_ENABLED=True,
    NEWSLETTER_STALE_DELIVERY_MINUTES=30,
    EMAIL_TIMEOUT=30,
)
class NewsletterCampaignTests(TestCase):

    # ======================================================
    # SETUP
    # ======================================================

    def setUp(self):

        mail.outbox = []

        self.subscriber_en = self.create_subscriber(
            email="english@example.com",
            language="en",
        )

        self.subscriber_rw = self.create_subscriber(
            email="kinyarwanda@example.com",
            language="rw",
        )

        self.campaign = NewsletterCampaign.objects.create(
            title="Test Newsletter #001",
            subject="Welcome to RwandaFitness",
            preview_text="Your fitness journey starts here.",
            language="en",
            content=(
                "<h2>Welcome to RwandaFitness</h2>"
                "<p>Stay connected. Stay strong.</p>"
            ),
        )

    # ======================================================
    # HELPERS
    # ======================================================

    def create_subscriber(
        self,
        email,
        language="en",
        active=True,
        confirmed=True,
    ):

        return Subscriber.objects.create(
            email=email,
            language=language,
            is_active=active,
            is_confirmed=confirmed,
            confirmed_at=(
                timezone.now() if confirmed else None
            ),
        )

    def prepare_test_campaign(self):

        send_test_email(
            campaign=self.campaign,
            recipient_email="test@example.com",
        )

        self.campaign.refresh_from_db()

        # prepare_campaign expects a campaign instance.
        prepare_campaign(self.campaign)

        self.campaign.refresh_from_db()

        # Remove the test email from the outbox.
        mail.outbox.clear()

        return self.campaign

    def get_authorizer(self):
        if not hasattr(self, "authorizer"):
            self.authorizer = self.create_account(
                "newsletter-admin@example.com", "admin",
                is_staff=True, is_superuser=True,
            )
        return self.authorizer

    def authorize_test_campaign(self, *, scheduled_at=None):
        self.campaign = authorize_campaign(
            self.campaign,
            authorized_by=self.get_authorizer(),
            scheduled_at=scheduled_at,
        )
        return self.campaign

    def prepare_and_authorize_campaign(self, *, scheduled_at=None):
        self.prepare_test_campaign()
        return self.authorize_test_campaign(scheduled_at=scheduled_at)

    def get_delivery(self):

        return NewsletterDelivery.objects.get(
            campaign=self.campaign,
            subscriber=self.subscriber_en,
        )

    def create_stale_delivery(self):

        self.prepare_and_authorize_campaign()

        start_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        claim_delivery(delivery.pk)

        NewsletterDelivery.objects.filter(
            pk=delivery.pk,
        ).update(
            last_attempt_at=(
                timezone.now() - timedelta(minutes=60)
            ),
        )

        delivery.refresh_from_db()

        return delivery

    # ======================================================
    # 01 - CAMPAIGN DEFAULT STATUS
    # ======================================================

    def test_campaign_default_status(self):

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.DRAFT,
        )

    # ======================================================
    # 02 - TEST EMAIL
    # ======================================================

    def test_send_test_email(self):

        send_test_email(
            campaign=self.campaign,
            recipient_email="test@example.com",
        )

        self.campaign.refresh_from_db()

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            ["test@example.com"],
        )

        self.assertTrue(
            mail.outbox[0].subject.startswith("[TEST]")
        )

        self.assertIsNotNone(
            self.campaign.test_sent_at,
        )

        self.assertEqual(
            self.campaign.test_sent_to,
            "test@example.com",
        )

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.DRAFT,
        )

    # ======================================================
    # 03 - TEST EMAIL REQUIRED
    # ======================================================

    def test_prepare_requires_test_email(self):

        with self.assertRaises(CampaignValidationError):

            prepare_campaign(self.campaign)

        self.campaign.refresh_from_db()

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.DRAFT,
        )

        self.assertEqual(
            self.campaign.deliveries.count(),
            0,
        )

    # ======================================================
    # 04 - PREPARE CAMPAIGN
    # ======================================================

    def test_prepare_campaign(self):

        self.prepare_test_campaign()

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.READY,
        )

        self.assertEqual(
            self.campaign.deliveries.count(),
            1,
        )

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.PENDING,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 05 - LANGUAGE FILTER
    # ======================================================

    def test_campaign_language_filter(self):

        self.prepare_test_campaign()

        emails = list(
            self.campaign.deliveries.values_list(
                "email",
                flat=True,
            )
        )

        self.assertIn(
            self.subscriber_en.email,
            emails,
        )

        self.assertNotIn(
            self.subscriber_rw.email,
            emails,
        )

    # ======================================================
    # 06 - INACTIVE SUBSCRIBER
    # ======================================================

    def test_inactive_subscriber_excluded(self):

        inactive = self.create_subscriber(
            email="inactive@example.com",
            active=False,
            confirmed=True,
        )

        self.prepare_test_campaign()

        self.assertFalse(
            self.campaign.deliveries.filter(
                subscriber=inactive,
            ).exists()
        )

    # ======================================================
    # 07 - UNCONFIRMED SUBSCRIBER
    # ======================================================

    def test_unconfirmed_subscriber_excluded(self):

        unconfirmed = self.create_subscriber(
            email="unconfirmed@example.com",
            active=False,
            confirmed=False,
        )

        self.prepare_test_campaign()

        self.assertFalse(
            self.campaign.deliveries.filter(
                subscriber=unconfirmed,
            ).exists()
        )

    # ======================================================
    # 08 - PREVENT DUPLICATE PREPARATION
    # ======================================================

    def test_prepare_campaign_is_idempotent(self):

        self.prepare_test_campaign()

        prepare_campaign(self.campaign)

        self.assertEqual(
            self.campaign.deliveries.count(),
            1,
        )

    # ======================================================
    # 09 - SENDING DISABLED
    # ======================================================

    @override_settings(
        NEWSLETTER_SENDING_ENABLED=False,
    )
    def test_sending_disabled(self):

        self.prepare_test_campaign()

        with self.assertRaises(
            DeliveryConfigurationError
        ):

            process_campaign(self.campaign.pk)

        self.campaign.refresh_from_db()

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.READY,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 10 - SUCCESSFUL CAMPAIGN
    # ======================================================

    def test_successful_campaign(self):

        self.prepare_and_authorize_campaign()

        result = process_campaign(
            self.campaign.pk,
        )

        delivery = self.get_delivery()

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.SENT,
        )

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENT,
        )

        self.assertEqual(
            delivery.attempt_count,
            1,
        )

        self.assertIsNotNone(
            delivery.sent_at,
        )

        self.assertIsNotNone(
            result.completed_at,
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            [self.subscriber_en.email],
        )

    # ======================================================
    # 11 - UNSUBSCRIBE HEADER
    # ======================================================

    def test_unsubscribe_header(self):

        self.prepare_and_authorize_campaign()

        process_campaign(self.campaign.pk)

        message = mail.outbox[0]

        self.assertIn(
            "List-Unsubscribe",
            message.extra_headers,
        )

        self.assertIn(
            str(self.subscriber_en.unsubscribe_token),
            message.extra_headers["List-Unsubscribe"],
        )

    # ======================================================
    # 12 - PREVENT DUPLICATE DELIVERY
    # ======================================================

    def test_prevent_duplicate_delivery(self):

        self.prepare_and_authorize_campaign()

        start_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        send_delivery(delivery.pk)

        send_delivery(delivery.pk)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.attempt_count,
            1,
        )

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENT,
        )

        self.assertEqual(len(mail.outbox), 1)

    # ======================================================
    # 13 - UNSUBSCRIBE BEFORE SENDING
    # ======================================================

    def test_unsubscribe_before_sending(self):

        self.prepare_and_authorize_campaign()

        self.subscriber_en.unsubscribe()

        result = process_campaign(
            self.campaign.pk,
        )

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SKIPPED,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.CANCELED,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 14 - LANGUAGE CHANGED BEFORE SENDING
    # ======================================================

    def test_language_changed_before_sending(self):

        self.prepare_and_authorize_campaign()

        self.subscriber_en.language = "rw"

        self.subscriber_en.save(
            update_fields=["language", "updated_at"],
        )

        process_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SKIPPED,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 15 - MESSAGE PREPARATION FAILURE
    # ======================================================

    @patch(
        "newsletter.delivery_services.build_campaign_message"
    )
    def test_message_preparation_failure(
        self,
        mock_build_message,
    ):

        self.prepare_and_authorize_campaign()

        mock_build_message.side_effect = ValueError(
            "Message preparation failed."
        )

        result = process_campaign(
            self.campaign.pk,
        )

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.FAILED,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.FAILED,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 16 - SMTP FAILURE
    # ======================================================

    def test_smtp_failure_becomes_uncertain(self):

        self.prepare_and_authorize_campaign()

        with patch(
            "django.core.mail.EmailMultiAlternatives.send",
            side_effect=TimeoutError("SMTP timeout"),
        ):

            result = process_campaign(
                self.campaign.pk,
            )

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.UNCERTAIN,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.PARTIAL,
        )

        self.assertEqual(
            delivery.attempt_count,
            1,
        )

        self.assertIsNone(delivery.sent_at)

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 17 - SMTP RETURNS ZERO
    # ======================================================

    def test_smtp_zero_result_becomes_uncertain(self):

        self.prepare_and_authorize_campaign()

        with patch(
            "django.core.mail.EmailMultiAlternatives.send",
            return_value=0,
        ):

            process_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.UNCERTAIN,
        )

    # ======================================================
    # 18 - NO AUTOMATIC RETRY
    # ======================================================

    def test_uncertain_delivery_is_not_retried(self):

        self.prepare_and_authorize_campaign()

        start_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        with patch(
            "django.core.mail.EmailMultiAlternatives.send",
            side_effect=TimeoutError("SMTP timeout"),
        ):

            send_delivery(delivery.pk)

        send_delivery(delivery.pk)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.UNCERTAIN,
        )

        self.assertEqual(
            delivery.attempt_count,
            1,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 19 - FUTURE SCHEDULE
    # ======================================================

    def test_future_campaign_cannot_start(self):

        self.prepare_and_authorize_campaign(
            scheduled_at=timezone.now() + timedelta(days=1),
        )

        with self.assertRaises(CampaignStatusError):

            start_campaign(self.campaign.pk)

        self.campaign.refresh_from_db()

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.QUEUED,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 20 - BATCH PROCESSING
    # ======================================================

    def test_batch_processing(self):

        self.create_subscriber(
            email="second@example.com",
            language="en",
        )

        self.prepare_and_authorize_campaign()

        result = process_campaign(
            self.campaign.pk,
            batch_size=1,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.SENDING,
        )

        self.assertEqual(result.sent_count, 1)
        self.assertEqual(result.pending_count, 1)

        result = process_campaign(
            self.campaign.pk,
            batch_size=1,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.SENT,
        )

        self.assertEqual(result.sent_count, 2)
        self.assertEqual(result.pending_count, 0)

        self.assertEqual(len(mail.outbox), 2)

    # ======================================================
    # 21 - RECENT DELIVERY NOT RECOVERED
    # ======================================================

    def test_recent_delivery_not_recovered(self):

        self.prepare_and_authorize_campaign()

        start_campaign(self.campaign.pk)

        delivery = self.get_delivery()

        claim_delivery(delivery.pk)

        result = recover_stale_deliveries(
            dry_run=True,
        )

        self.assertEqual(
            result["stale_count"],
            0,
        )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENDING,
        )

    # ======================================================
    # 22 - RECOVERY DRY RUN
    # ======================================================

    def test_recovery_dry_run(self):

        delivery = self.create_stale_delivery()

        result = recover_stale_deliveries(
            dry_run=True,
        )

        self.assertEqual(
            result["stale_count"],
            1,
        )

        self.assertEqual(
            result["recovered_count"],
            0,
        )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENDING,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 23 - RECOVERY REQUIRES CONFIRMATION
    # ======================================================

    def test_recovery_requires_workers_stopped(self):

        delivery = self.create_stale_delivery()

        with self.assertRaises(DeliveryError):

            recover_stale_deliveries(
                dry_run=False,
                workers_stopped=False,
            )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENDING,
        )

    # ======================================================
    # 24 - RECOVER INTERRUPTED DELIVERY
    # ======================================================

    def test_recover_interrupted_delivery(self):

        delivery = self.create_stale_delivery()

        result = recover_stale_deliveries(
            dry_run=False,
            workers_stopped=True,
        )

        delivery.refresh_from_db()

        self.campaign.refresh_from_db()

        self.assertEqual(
            result["recovered_count"],
            1,
        )

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.UNCERTAIN,
        )

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.PARTIAL,
        )

        self.assertIsNone(delivery.sent_at)

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 25 - RECOVERY IS IDEMPOTENT
    # ======================================================

    def test_recovery_is_idempotent(self):

        self.create_stale_delivery()

        recover_stale_deliveries(
            dry_run=False,
            workers_stopped=True,
        )

        result = recover_stale_deliveries(
            dry_run=False,
            workers_stopped=True,
        )

        self.assertEqual(
            result["recovered_count"],
            0,
        )

    # ======================================================
    # 26 - FINALIZATION WITH PENDING DELIVERIES
    # ======================================================

    def test_campaign_with_pending_not_finalized(self):

        self.prepare_and_authorize_campaign()

        start_campaign(self.campaign.pk)

        result = finalize_campaign(
            self.campaign.pk,
        )

        self.assertEqual(
            result.status,
            NewsletterCampaign.Status.SENDING,
        )

        self.assertIsNone(result.completed_at)

    # ======================================================
    # 27 - COMMAND DRY RUN
    # ======================================================

    def test_command_dry_run(self):

        self.prepare_test_campaign()

        output = StringIO()

        call_command(
            "send_newsletters",
            "--dry-run",
            stdout=output,
        )

        self.assertIn(
            "DRY RUN",
            output.getvalue(),
        )

        self.campaign.refresh_from_db()

        self.assertEqual(
            self.campaign.status,
            NewsletterCampaign.Status.READY,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 28 - COMMAND RECOVERY DRY RUN
    # ======================================================

    def test_command_recovery_dry_run(self):

        delivery = self.create_stale_delivery()

        output = StringIO()

        call_command(
            "send_newsletters",
            "--recover-stale",
            "--dry-run",
            stdout=output,
        )

        self.assertIn(
            "Stale deliveries: 1",
            output.getvalue(),
        )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.SENDING,
        )

        self.assertEqual(len(mail.outbox), 0)

    # ======================================================
    # 29 - COMMAND RECOVERY PROTECTION
    # ======================================================

    def test_command_recovery_protection(self):

        self.create_stale_delivery()

        with self.assertRaises(CommandError):

            call_command(
                "send_newsletters",
                "--recover-stale",
                stdout=StringIO(),
            )

    # ======================================================
    # 30 - COMMAND ACTUAL RECOVERY
    # ======================================================

    def test_command_actual_recovery(self):

        delivery = self.create_stale_delivery()

        output = StringIO()

        call_command(
            "send_newsletters",
            "--recover-stale",
            "--workers-stopped",
            stdout=output,
        )

        self.assertIn(
            "Recovered deliveries: 1",
            output.getvalue(),
        )

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            NewsletterDelivery.Status.UNCERTAIN,
        )

        self.assertEqual(len(mail.outbox), 0)
    # ======================================================
    # AUDIENCE TESTS
    # ======================================================

    def create_account(self, email, role, **kwargs):
        return get_user_model().objects.create_user(
            username=email, email=email, role=role,
            email_verified=kwargs.pop('email_verified', True),
            **kwargs,
        )

    def set_audience(self, audience):
        self.campaign.audience = audience
        self.campaign.save(update_fields=['audience', 'updated_at'])

    def assert_recipients(self, *subscribers):
        self.assertCountEqual(
            self.campaign.deliveries.values_list('email', flat=True),
            [subscriber.email for subscriber in subscribers],
        )

    def test_audience_all_subscribers(self):
        self.set_audience(NewsletterCampaign.Audience.ALL_SUBSCRIBERS)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en)

    def test_audience_all_coaches(self):
        self.create_account(self.subscriber_en.email, 'coach')
        client = self.create_subscriber('client@example.com')
        self.create_account(client.email, 'client')
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en)

    def test_audience_all_clients(self):
        self.create_account(self.subscriber_en.email, 'client')
        coach = self.create_subscriber('coach@example.com')
        self.create_account(coach.email, 'coach')
        self.set_audience(NewsletterCampaign.Audience.ALL_CLIENTS)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en)

    def test_audience_coaches_and_clients(self):
        self.create_account(self.subscriber_en.email, 'coach')
        client = self.create_subscriber('client@example.com')
        self.create_account(client.email, 'client')
        admin = self.create_subscriber('admin@example.com')
        self.create_account(admin.email, 'admin')
        self.create_subscriber('visitor@example.com')
        self.set_audience(NewsletterCampaign.Audience.COACHES_AND_CLIENTS)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en, client)

    def test_role_audience_excludes_ineligible_accounts(self):
        self.create_account(self.subscriber_en.email, 'coach')
        self.create_account(self.subscriber_rw.email, 'coach')
        for email, options in [
            ('disabled@example.com', {'is_active': False}),
            ('unverified@example.com', {'email_verified': False}),
        ]:
            self.create_subscriber(email)
            self.create_account(email, 'coach', **options)
        self.create_account('no-consent@example.com', 'coach')
        inactive = self.create_subscriber('inactive-coach@example.com', active=False)
        self.create_account(inactive.email, 'coach')
        pending = self.create_subscriber('pending-coach@example.com', active=False, confirmed=False)
        self.create_account(pending.email, 'coach')
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en)

    def test_custom_audience(self):
        self.create_subscriber('not-selected@example.com')
        self.set_audience(NewsletterCampaign.Audience.CUSTOM)
        self.campaign.selected_subscribers.add(self.subscriber_en, self.subscriber_rw)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en)

    def test_custom_audience_requires_selection(self):
        self.set_audience(NewsletterCampaign.Audience.CUSTOM)
        send_test_email(self.campaign, 'test@example.com')
        with self.assertRaises(CampaignValidationError):
            prepare_campaign(self.campaign)
        self.assertFalse(self.campaign.deliveries.exists())

    def test_empty_role_audience_rejected(self):
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        send_test_email(self.campaign, 'test@example.com')
        with self.assertRaises(CampaignValidationError):
            prepare_campaign(self.campaign)
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.DRAFT)
        self.assertFalse(self.campaign.deliveries.exists())

    def test_role_changed_before_sending(self):
        user = self.create_account(self.subscriber_en.email, 'coach')
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        self.prepare_and_authorize_campaign()
        user.role = 'client'
        user.save(update_fields=['role'])
        result = process_campaign(self.campaign.pk)
        self.assertEqual(self.get_delivery().status, NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(result.status, NewsletterCampaign.Status.CANCELED)
        self.assertEqual(len(mail.outbox), 0)

    def test_custom_recipient_removed_before_sending(self):
        self.set_audience(NewsletterCampaign.Audience.CUSTOM)
        self.campaign.selected_subscribers.add(self.subscriber_en)
        self.prepare_and_authorize_campaign()
        self.campaign.selected_subscribers.remove(self.subscriber_en)
        process_campaign(self.campaign.pk)
        self.assertEqual(self.get_delivery().status, NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(len(mail.outbox), 0)

    def test_role_changed_during_message_preparation(self):
        from .campaign_services import build_campaign_message
        user = self.create_account(self.subscriber_en.email, 'coach')
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        self.prepare_and_authorize_campaign()

        def build_then_change(**kwargs):
            message = build_campaign_message(**kwargs)
            user.role = 'client'
            user.save(update_fields=['role'])
            return message

        with patch('newsletter.delivery_services.build_campaign_message', side_effect=build_then_change):
            process_campaign(self.campaign.pk)
        self.assertEqual(self.get_delivery().status, NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(len(mail.outbox), 0)

    def audience_form(self, audience, subscribers, language="en"):
        return NewsletterCampaignForm(data={
            'title': self.campaign.title,
            'subject': self.campaign.subject,
            'preview_text': self.campaign.preview_text,
            'language': language,
            'content': self.campaign.content,
            'audience': audience,
            'selected_subscribers': [s.pk for s in subscribers],
        }, instance=self.campaign)

    def test_custom_form_requires_recipients(self):
        form = self.audience_form(NewsletterCampaign.Audience.CUSTOM, [])
        self.assertFalse(form.is_valid())
        self.assertIn('selected_subscribers', form.errors)

    def test_custom_form_rejects_wrong_language(self):
        form = self.audience_form(NewsletterCampaign.Audience.CUSTOM, [self.subscriber_rw])
        self.assertFalse(form.is_valid())
        self.assertIn('selected_subscribers', form.errors)

    def test_custom_form_saves_selection(self):
        form = self.audience_form(NewsletterCampaign.Audience.CUSTOM, [self.subscriber_en])
        self.assertTrue(form.is_valid(), form.errors)
        campaign = form.save()
        self.assertCountEqual(campaign.selected_subscribers.values_list('pk', flat=True), [self.subscriber_en.pk])

    def test_automatic_form_clears_custom_selection(self):
        self.campaign.selected_subscribers.add(self.subscriber_en)
        form = self.audience_form(NewsletterCampaign.Audience.ALL_CLIENTS, [self.subscriber_en])
        self.assertTrue(form.is_valid(), form.errors)
        campaign = form.save()
        self.assertFalse(campaign.selected_subscribers.exists())

    # ======================================================
    # BILINGUAL CAMPAIGN TESTS
    # ======================================================

    def set_bilingual(self):
        self.campaign.language = NewsletterCampaign.Language.BILINGUAL
        self.campaign.content = (
            "<h2>Welcome to RwandaFitness</h2>"
            "<p>Murakaza neza muri RwandaFitness!</p>"
        )
        self.campaign.save(update_fields=["language", "content", "updated_at"])

    def test_bilingual_language_compatibility(self):
        self.set_bilingual()
        self.assertTrue(self.campaign.is_bilingual)
        self.assertCountEqual(self.campaign.accepted_languages, ["en", "rw"])
        self.assertTrue(self.campaign.accepts_language("en"))
        self.assertTrue(self.campaign.accepts_language("rw"))
        self.assertFalse(self.campaign.accepts_language("bi"))
        self.assertNotIn("bi", Subscriber.Language.values)

    def test_bilingual_preparation_preserves_recipient_languages(self):
        self.set_bilingual()
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en, self.subscriber_rw)
        self.assertCountEqual(
            self.campaign.deliveries.values_list("email", "language"),
            [(self.subscriber_en.email, "en"), (self.subscriber_rw.email, "rw")],
        )
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.READY)
        self.assertEqual(len(mail.outbox), 0)

    def test_bilingual_excludes_inactive_and_unconfirmed(self):
        self.set_bilingual()
        for language in ("en", "rw"):
            self.create_subscriber(f"inactive-{language}@example.com", language, active=False)
            self.create_subscriber(f"pending-{language}@example.com", language, active=False, confirmed=False)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en, self.subscriber_rw)

    def test_bilingual_custom_audience(self):
        self.set_bilingual()
        self.create_subscriber("not-selected@example.com", "rw")
        self.set_audience(NewsletterCampaign.Audience.CUSTOM)
        self.campaign.selected_subscribers.add(self.subscriber_en, self.subscriber_rw)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en, self.subscriber_rw)

    def test_bilingual_custom_form_accepts_mixed_languages(self):
        form = self.audience_form(
            NewsletterCampaign.Audience.CUSTOM,
            [self.subscriber_en, self.subscriber_rw],
            language="bi",
        )
        self.assertTrue(form.is_valid(), form.errors)
        campaign = form.save()
        self.assertEqual(campaign.language, "bi")
        self.assertCountEqual(campaign.selected_subscribers.values_list("pk", flat=True),
                              [self.subscriber_en.pk, self.subscriber_rw.pk])

    def test_bilingual_coach_audience(self):
        self.set_bilingual()
        self.create_account(self.subscriber_en.email, "coach")
        self.create_account(self.subscriber_rw.email, "coach")
        client = self.create_subscriber("client-rw@example.com", "rw")
        self.create_account(client.email, "client")
        self.create_account("no-consent@example.com", "coach")
        self.set_audience(NewsletterCampaign.Audience.ALL_COACHES)
        self.prepare_test_campaign()
        self.assert_recipients(self.subscriber_en, self.subscriber_rw)

    def test_bilingual_test_email_renders_both_languages(self):
        self.set_bilingual()
        send_test_email(self.campaign, "test@example.com")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        html = message.alternatives[0][0]
        for body in (message.body, html):
            self.assertIn("Stay Connected.", body)
            self.assertIn("Dukomeze kuba hafi.", body)
            self.assertIn("Murakaza neza muri RwandaFitness!", body)
            self.assertNotIn("/bi", body)
        self.assertNotIn("List-Unsubscribe", message.extra_headers)
        self.assertNotIn("/newsletter/unsubscribe/", html)
        self.assertNotIn('lang="bi"', html)

    def test_bilingual_send_once_with_localized_links(self):
        self.set_bilingual()
        self.prepare_test_campaign()
        prepare_campaign(self.campaign)
        self.authorize_test_campaign()
        result = process_campaign(self.campaign.pk)
        self.assertEqual(result.status, NewsletterCampaign.Status.SENT)
        self.assertEqual(result.sent_count, 2)
        self.assertEqual(len(mail.outbox), 2)
        self.assertCountEqual([m.to[0] for m in mail.outbox],
                              [self.subscriber_en.email, self.subscriber_rw.email])
        for subscriber in (self.subscriber_en, self.subscriber_rw):
            message = next(m for m in mail.outbox if m.to == [subscriber.email])
            url = f"https://rwandafitness.example.com/{subscriber.language}"
            unsubscribe = f"{url}/newsletter/unsubscribe/{subscriber.unsubscribe_token}"
            self.assertIn(unsubscribe, message.extra_headers["List-Unsubscribe"])
            for body in (message.body, message.alternatives[0][0]):
                self.assertIn(unsubscribe, body)
                self.assertIn("Stay Connected.", body)
                self.assertIn("Dukomeze kuba hafi.", body)
                self.assertNotIn("/bi", body)
            self.assertIn(f'href="{url}"', message.alternatives[0][0])
        for delivery in self.campaign.deliveries.all():
            send_delivery(delivery.pk)
            delivery.refresh_from_db()
            self.assertEqual(delivery.attempt_count, 1)
        self.assertEqual(len(mail.outbox), 2)

    def test_bilingual_language_change_after_preparation(self):
        self.set_bilingual()
        self.prepare_and_authorize_campaign()
        self.subscriber_en.language = "rw"
        self.subscriber_en.save(update_fields=["language", "updated_at"])
        self.assertFalse(self.get_delivery().can_send)
        process_campaign(self.campaign.pk)
        self.assertEqual(self.get_delivery().status, NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.subscriber_rw.email])

    def test_bilingual_unsubscribe_after_preparation(self):
        self.set_bilingual()
        self.prepare_and_authorize_campaign()
        self.subscriber_rw.unsubscribe()
        process_campaign(self.campaign.pk)
        self.assertEqual(self.campaign.deliveries.get(subscriber=self.subscriber_rw).status,
                         NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.subscriber_en.email])

    def test_kinyarwanda_only_campaign(self):
        self.campaign.language = "rw"
        self.campaign.save(update_fields=["language", "updated_at"])
        self.prepare_and_authorize_campaign()
        self.assert_recipients(self.subscriber_rw)
        process_campaign(self.campaign.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Dukomeze kuba hafi.", mail.outbox[0].body)
        self.assertNotIn("Stay Connected.", mail.outbox[0].body)

    def test_bilingual_relative_links_default_to_english(self):
        self.set_bilingual()
        self.campaign.content = '<p><a href="articles/">Read</a> <a href="/rw/articles/">Soma</a></p>'
        self.campaign.save(update_fields=["content", "updated_at"])
        send_test_email(self.campaign, "test@example.com")
        html = mail.outbox[0].alternatives[0][0]
        self.assertIn('href="https://rwandafitness.example.com/en/articles/"', html)
        self.assertIn('href="https://rwandafitness.example.com/rw/articles/"', html)



    # ======================================================
    # EXPLICIT AUTHORIZATION AND DISPATCH
    # ======================================================

    def test_ready_campaign_cannot_send_without_authorization(self):
        self.prepare_test_campaign()
        with self.assertRaises(CampaignStatusError):
            process_campaign(self.campaign.pk)
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.READY)
        self.assertIsNone(self.campaign.authorized_at)
        self.assertEqual(self.get_delivery().status, NewsletterDelivery.Status.PENDING)
        self.assertEqual(len(mail.outbox), 0)

    def test_authorization_records_actor_without_sending(self):
        self.prepare_and_authorize_campaign()
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.QUEUED)
        self.assertEqual(self.campaign.authorized_by_id, self.get_authorizer().pk)
        self.assertIsNotNone(self.campaign.authorized_at)
        self.assertIsNone(self.campaign.queued_at)
        self.assertIsNone(self.campaign.scheduled_at)
        self.assertEqual(len(mail.outbox), 0)

    def test_duplicate_authorization_rejected(self):
        self.prepare_and_authorize_campaign()
        original = self.campaign.authorized_at
        with self.assertRaises(CampaignStatusError):
            self.authorize_test_campaign()
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.authorized_at, original)

    def test_staff_without_permission_cannot_authorize(self):
        self.prepare_test_campaign()
        staff = self.create_account("staff@example.com", "admin", is_staff=True)
        with self.assertRaises(CampaignValidationError):
            authorize_campaign(self.campaign, authorized_by=staff)
        self.campaign.refresh_from_db()
        self.assertIsNone(self.campaign.authorized_at)

    def test_draft_cannot_be_authorized(self):
        with self.assertRaises(CampaignStatusError):
            self.authorize_test_campaign()

    def test_past_schedule_rejected(self):
        self.prepare_test_campaign()
        with self.assertRaises(CampaignValidationError):
            self.authorize_test_campaign(scheduled_at=timezone.now() - timedelta(minutes=1))
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.READY)

    def test_due_scheduled_campaign_can_send(self):
        due = timezone.now() + timedelta(minutes=5)
        self.prepare_and_authorize_campaign(scheduled_at=due)
        with patch("django.utils.timezone.now", return_value=due + timedelta(seconds=1)):
            result = process_campaign(self.campaign.pk)
        self.assertEqual(result.status, NewsletterCampaign.Status.SENT)
        self.assertEqual(len(mail.outbox), 1)

    def test_authorized_campaign_blocked_when_disabled(self):
        self.prepare_and_authorize_campaign()
        with override_settings(NEWSLETTER_SENDING_ENABLED=False):
            with self.assertRaises(DeliveryConfigurationError):
                process_campaign(self.campaign.pk)
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.QUEUED)
        self.assertEqual(len(mail.outbox), 0)

    def test_send_now_form_requires_confirmation(self):
        self.prepare_test_campaign()
        self.assertFalse(SendNowForm({}, campaign=self.campaign).is_valid())
        self.assertTrue(SendNowForm({"confirm": "on"}, campaign=self.campaign).is_valid())

    def test_schedule_form_rejects_past_date(self):
        self.prepare_test_campaign()
        past = timezone.localtime(timezone.now() - timedelta(days=1))
        form = ScheduleCampaignForm({"confirm": "on", "scheduled_at": past.strftime("%Y-%m-%dT%H:%M")}, campaign=self.campaign)
        self.assertFalse(form.is_valid())
        self.assertIn("scheduled_at", form.errors)

    def test_dispatcher_excludes_ready_and_future_campaigns(self):
        from .tasks import get_dispatchable_campaigns
        self.prepare_test_campaign()
        self.assertFalse(get_dispatchable_campaigns().filter(pk=self.campaign.pk).exists())
        self.authorize_test_campaign(scheduled_at=timezone.now() + timedelta(days=1))
        self.assertFalse(get_dispatchable_campaigns().filter(pk=self.campaign.pk).exists())

    def test_dispatcher_includes_authorized_due_campaign(self):
        from .tasks import get_dispatchable_campaigns
        self.prepare_and_authorize_campaign()
        self.assertTrue(get_dispatchable_campaigns().filter(pk=self.campaign.pk).exists())

    def test_admin_get_does_not_authorize(self):
        self.prepare_test_campaign()
        self.client.force_login(self.get_authorizer())
        url = reverse("admin:newsletter_newslettercampaign_send_now", args=[self.campaign.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.campaign.refresh_from_db()
        self.assertIsNone(self.campaign.authorized_at)

    def test_admin_post_disabled_does_not_authorize(self):
        self.prepare_test_campaign()
        self.client.force_login(self.get_authorizer())
        url = reverse("admin:newsletter_newslettercampaign_send_now", args=[self.campaign.pk])
        with override_settings(NEWSLETTER_SENDING_ENABLED=False):
            with patch("newsletter.admin.enqueue_newsletter_campaign") as enqueue:
                self.client.post(url, {"confirm": "on"})
                enqueue.assert_not_called()
        self.campaign.refresh_from_db()
        self.assertIsNone(self.campaign.authorized_at)
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.READY)

    def test_admin_send_now_enqueues_after_commit(self):
        self.prepare_test_campaign()
        self.client.force_login(self.get_authorizer())
        url = reverse("admin:newsletter_newslettercampaign_send_now", args=[self.campaign.pk])
        with patch("newsletter.admin.enqueue_newsletter_campaign") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(url, {"confirm": "on"})
                self.assertEqual(response.status_code, 302)
                enqueue.assert_not_called()
            enqueue.assert_called_once_with(self.campaign.pk)
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, NewsletterCampaign.Status.QUEUED)
        self.assertEqual(len(mail.outbox), 0)
