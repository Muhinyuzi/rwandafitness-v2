
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from .models import Subscriber


@override_settings(
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),
    DEFAULT_FROM_EMAIL="newsletter@example.com",
    FRONTEND_URL="http://localhost:3000",
)
class NewsletterTests(APITestCase):

    def setUp(self):
        cache.clear()

        self.subscribe_url = reverse(
            "newsletter:subscribe"
        )

        self.confirm_url = reverse(
            "newsletter:confirm"
        )

        self.unsubscribe_url = reverse(
            "newsletter:unsubscribe"
        )

        self.email = "subscriber@example.com"

    def tearDown(self):
        cache.clear()

    # =====================================================
    # HELPERS
    # =====================================================

    def create_pending_subscriber(self, **kwargs):
        defaults = {
            "email": self.email,
            "language": Subscriber.Language.ENGLISH,
            "is_active": False,
            "is_confirmed": False,
            "confirmation_sent_at": timezone.now(),
        }

        defaults.update(kwargs)

        return Subscriber.objects.create(**defaults)

    def create_active_subscriber(self, **kwargs):
        subscriber = self.create_pending_subscriber(
            **kwargs
        )

        subscriber.confirm_subscription()

        return subscriber

    # =====================================================
    # SUBSCRIBE
    # =====================================================

    def test_subscribe_successfully(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(response.data["success"])

        subscriber = Subscriber.objects.get(
            email=self.email,
        )

        self.assertFalse(subscriber.is_active)
        self.assertFalse(subscriber.is_confirmed)

        self.assertIsNotNone(
            subscriber.confirmation_sent_at
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            [self.email],
        )

        self.assertIn(
            str(subscriber.confirmation_token),
            mail.outbox[0].body,
        )

    # =====================================================
    # EMAIL NORMALIZATION
    # =====================================================

    def test_email_normalization(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": "  SUBSCRIBER@EXAMPLE.COM  ",
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(
            Subscriber.objects.filter(
                email=self.email,
            ).exists()
        )

    # =====================================================
    # INVALID EMAIL
    # =====================================================

    def test_invalid_email(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": "invalid-email",
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Subscriber.objects.count(),
            0,
        )

        self.assertEqual(len(mail.outbox), 0)

    # =====================================================
    # MISSING EMAIL
    # =====================================================

    def test_missing_email(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # INVALID LANGUAGE
    # =====================================================

    def test_invalid_language(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "fr",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Subscriber.objects.count(),
            0,
        )

    # =====================================================
    # DEFAULT LANGUAGE
    # =====================================================

    def test_default_language(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        subscriber = Subscriber.objects.get(
            email=self.email,
        )

        self.assertEqual(
            subscriber.language,
            Subscriber.Language.ENGLISH,
        )

    # =====================================================
    # KINYARWANDA SUBSCRIPTION
    # =====================================================

    def test_kinyarwanda_subscription(self):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "rw",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        subscriber = Subscriber.objects.get(
            email=self.email,
        )

        self.assertEqual(
            subscriber.language,
            Subscriber.Language.KINYARWANDA,
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertIn(
            "/rw/newsletter/confirm/",
            mail.outbox[0].body,
        )

        self.assertIn(
            "Emeza",
            mail.outbox[0].subject,
        )

    # =====================================================
    # DUPLICATE SUBSCRIPTION
    # =====================================================

    def test_duplicate_subscription(self):
        payload = {
            "email": self.email,
            "language": "en",
        }

        first_response = self.client.post(
            self.subscribe_url,
            payload,
            format="json",
        )

        subscriber = Subscriber.objects.get(
            email=self.email,
        )

        original_token = subscriber.confirmation_token

        second_response = self.client.post(
            self.subscribe_url,
            payload,
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            Subscriber.objects.count(),
            1,
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            subscriber.confirmation_token,
            original_token,
        )

    # =====================================================
    # ALREADY ACTIVE SUBSCRIBER
    # =====================================================

    def test_already_active_subscriber(self):
        subscriber = self.create_active_subscriber()

        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "en",
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(subscriber.is_active)
        self.assertTrue(subscriber.is_confirmed)

        self.assertEqual(len(mail.outbox), 0)

    # =====================================================
    # RESEND CONFIRMATION
    # =====================================================

    def test_resend_confirmation_after_cooldown(self):
        subscriber = self.create_pending_subscriber(
            confirmation_sent_at=(
                timezone.now() - timedelta(minutes=6)
            ),
        )

        old_token = subscriber.confirmation_token

        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "en",
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertNotEqual(
            subscriber.confirmation_token,
            old_token,
        )

        self.assertEqual(len(mail.outbox), 1)

    # =====================================================
    # CONFIRM SUBSCRIPTION
    # =====================================================

    def test_confirm_subscription(self):
        subscriber = self.create_pending_subscriber()

        old_token = subscriber.confirmation_token

        response = self.client.post(
            self.confirm_url,
            {
                "token": str(old_token),
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(subscriber.is_active)
        self.assertTrue(subscriber.is_confirmed)

        self.assertTrue(
            subscriber.can_receive_newsletter
        )

        self.assertIsNotNone(
            subscriber.confirmed_at
        )

        self.assertNotEqual(
            subscriber.confirmation_token,
            old_token,
        )

    # =====================================================
    # INVALID CONFIRMATION TOKEN
    # =====================================================

    def test_invalid_confirmation_token(self):
        response = self.client.post(
            self.confirm_url,
            {
                "token": str(uuid.uuid4()),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # MALFORMED TOKEN
    # =====================================================

    def test_malformed_confirmation_token(self):
        response = self.client.post(
            self.confirm_url,
            {
                "token": "invalid-token",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # EXPIRED CONFIRMATION TOKEN
    # =====================================================

    def test_expired_confirmation_token(self):
        subscriber = self.create_pending_subscriber(
            confirmation_sent_at=(
                timezone.now() - timedelta(hours=25)
            ),
        )

        response = self.client.post(
            self.confirm_url,
            {
                "token": str(
                    subscriber.confirmation_token
                ),
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_410_GONE,
        )

        self.assertFalse(subscriber.is_active)
        self.assertFalse(subscriber.is_confirmed)

    # =====================================================
    # CONFIRMATION WITHOUT EMAIL REQUEST
    # =====================================================

    def test_confirmation_without_sent_email(self):
        subscriber = self.create_pending_subscriber(
            confirmation_sent_at=None,
        )

        response = self.client.post(
            self.confirm_url,
            {
                "token": str(
                    subscriber.confirmation_token
                ),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # CONFIRMATION TOKEN REUSE
    # =====================================================

    def test_confirmation_token_cannot_be_reused(self):
        subscriber = self.create_pending_subscriber()

        token = str(subscriber.confirmation_token)

        first_response = self.client.post(
            self.confirm_url,
            {"token": token},
            format="json",
        )

        second_response = self.client.post(
            self.confirm_url,
            {"token": token},
            format="json",
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # UNSUBSCRIBE
    # =====================================================

    def test_unsubscribe_successfully(self):
        subscriber = self.create_active_subscriber()

        response = self.client.post(
            self.unsubscribe_url,
            {
                "token": str(
                    subscriber.unsubscribe_token
                ),
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(subscriber.is_active)

        self.assertFalse(
            subscriber.can_receive_newsletter
        )

        self.assertIsNotNone(
            subscriber.unsubscribed_at
        )

    # =====================================================
    # INVALID UNSUBSCRIBE TOKEN
    # =====================================================

    def test_invalid_unsubscribe_token(self):
        response = self.client.post(
            self.unsubscribe_url,
            {
                "token": str(uuid.uuid4()),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # =====================================================
    # REPEATED UNSUBSCRIBE
    # =====================================================

    def test_repeated_unsubscribe(self):
        subscriber = self.create_active_subscriber()

        payload = {
            "token": str(
                subscriber.unsubscribe_token
            ),
        }

        first_response = self.client.post(
            self.unsubscribe_url,
            payload,
            format="json",
        )

        subscriber.refresh_from_db()

        first_unsubscribed_at = (
            subscriber.unsubscribed_at
        )

        second_response = self.client.post(
            self.unsubscribe_url,
            payload,
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            subscriber.unsubscribed_at,
            first_unsubscribed_at,
        )

        self.assertFalse(subscriber.is_active)

    # =====================================================
    # RESUBSCRIBE
    # =====================================================

    def test_resubscribe_after_unsubscribe(self):
        subscriber = self.create_active_subscriber(
            confirmation_sent_at=(
                timezone.now() - timedelta(minutes=10)
            ),
        )

        subscriber.unsubscribe()

        old_token = subscriber.confirmation_token

        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "rw",
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(subscriber.is_active)
        self.assertFalse(subscriber.is_confirmed)

        self.assertEqual(
            subscriber.language,
            Subscriber.Language.KINYARWANDA,
        )

        self.assertNotEqual(
            subscriber.confirmation_token,
            old_token,
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            Subscriber.objects.count(),
            1,
        )

        # Confirm the new subscription.
        confirm_response = self.client.post(
            self.confirm_url,
            {
                "token": str(
                    subscriber.confirmation_token
                ),
            },
            format="json",
        )

        subscriber.refresh_from_db()

        self.assertEqual(
            confirm_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(subscriber.is_active)
        self.assertTrue(subscriber.is_confirmed)

        self.assertIsNone(
            subscriber.unsubscribed_at
        )

    # =====================================================
    # EMAIL DELIVERY FAILURE
    # =====================================================

    @patch(
        "newsletter.services.send_mail",
        side_effect=Exception("SMTP unavailable"),
    )
    def test_email_delivery_failure(self, mocked_send_mail):
        response = self.client.post(
            self.subscribe_url,
            {
                "email": self.email,
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertFalse(response.data["success"])

        subscriber = Subscriber.objects.get(
            email=self.email,
        )

        self.assertFalse(subscriber.is_active)
        self.assertFalse(subscriber.is_confirmed)

        self.assertIsNone(
            subscriber.confirmation_sent_at
        )

        mocked_send_mail.assert_called_once()

    # =====================================================
    # RETRY AFTER EMAIL FAILURE
    # =====================================================

    def test_retry_after_email_failure(self):
        payload = {
            "email": self.email,
            "language": "en",
        }

        with patch(
            "newsletter.services.send_mail",
            side_effect=Exception("SMTP unavailable"),
        ):
            first_response = self.client.post(
                self.subscribe_url,
                payload,
                format="json",
            )

        second_response = self.client.post(
            self.subscribe_url,
            payload,
            format="json",
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            Subscriber.objects.count(),
            1,
        )

    # =====================================================
    # SUBSCRIPTION THROTTLING
    # =====================================================

    def test_subscription_throttling(self):
        for index in range(5):
            response = self.client.post(
                self.subscribe_url,
                {
                    "email": (
                        f"subscriber{index}@example.com"
                    ),
                    "language": "en",
                },
                format="json",
            )

            self.assertEqual(
                response.status_code,
                status.HTTP_200_OK,
            )

        response = self.client.post(
            self.subscribe_url,
            {
                "email": "extra@example.com",
                "language": "en",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

        self.assertEqual(
            Subscriber.objects.count(),
            5,
        )

        self.assertEqual(len(mail.outbox), 5)

    # =====================================================
    # GET REQUESTS ARE NOT ALLOWED
    # =====================================================

    def test_get_requests_not_allowed(self):
        for url in (
            self.subscribe_url,
            self.confirm_url,
            self.unsubscribe_url,
        ):
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
