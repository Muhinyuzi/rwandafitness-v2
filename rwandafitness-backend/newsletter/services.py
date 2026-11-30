
from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Subscriber


logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

CONFIRMATION_EXPIRATION = timedelta(hours=24)

CONFIRMATION_COOLDOWN = timedelta(minutes=5)


# =========================================================
# EXCEPTIONS
# =========================================================

class NewsletterError(Exception):
    pass


class InvalidTokenError(NewsletterError):
    pass


class ExpiredTokenError(NewsletterError):
    pass


class NewsletterEmailError(NewsletterError):
    pass


# =========================================================
# FRONTEND URL
# =========================================================

def get_frontend_url():
    return getattr(
        settings,
        "FRONTEND_URL",
        "http://localhost:3000",
    ).rstrip("/")


# =========================================================
# CONFIRMATION URL
# =========================================================

def build_confirmation_url(subscriber: Subscriber):
    frontend_url = get_frontend_url()

    return (
        f"{frontend_url}/"
        f"{subscriber.language}/newsletter/confirm/"
        f"{subscriber.confirmation_token}"
    )


# =========================================================
# UNSUBSCRIBE URL
# =========================================================

def build_unsubscribe_url(subscriber: Subscriber):
    frontend_url = get_frontend_url()

    return (
        f"{frontend_url}/"
        f"{subscriber.language}/newsletter/unsubscribe/"
        f"{subscriber.unsubscribe_token}"
    )


# =========================================================
# SEND CONFIRMATION EMAIL
# =========================================================

def send_confirmation_email(subscriber: Subscriber):
    confirmation_url = build_confirmation_url(
        subscriber,
    )

    if subscriber.language == Subscriber.Language.KINYARWANDA:
        subject = (
            "Emeza ko wifuza kwakira "
            "amakuru ya RwandaFitness"
        )

        message = (
            "Muraho,\n\n"
            "Murakoze kwiyandikisha kugira ngo "
            "mujye mwakira amakuru ya RwandaFitness.\n\n"
            "Kanda kuri iyi link kugira ngo "
            "wemeze ko wiyandikishije:\n\n"
            f"{confirmation_url}\n\n"
            "Iyi link izamara amasaha 24.\n\n"
            "Niba atari wowe wasabye kwiyandikisha, "
            "wirengagize ubu butumwa.\n\n"
            "RwandaFitness Team\n"
            "Stronger. Better. Life."
        )

    else:
        subject = (
            "Confirm your RwandaFitness "
            "newsletter subscription"
        )

        message = (
            "Hello,\n\n"
            "Thank you for subscribing to "
            "the RwandaFitness newsletter.\n\n"
            "Please click the link below "
            "to confirm your subscription:\n\n"
            f"{confirmation_url}\n\n"
            "This link expires in 24 hours.\n\n"
            "If you did not request this subscription, "
            "simply ignore this email.\n\n"
            "RwandaFitness Team\n"
            "Stronger. Better. Life."
        )

    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[
                subscriber.email,
            ],
            fail_silently=False,
        )

        if sent_count != 1:
            raise NewsletterEmailError(
                "Confirmation email could not be sent."
            )

    except Exception as exc:
        logger.error(
            "Newsletter confirmation email failed "
            "for subscriber_id=%s",
            subscriber.pk,
        )

        raise NewsletterEmailError(
            "Unable to send confirmation email."
        ) from exc


# =========================================================
# SUBSCRIBE
# =========================================================

def subscribe(
    email: str,
    language: str = Subscriber.Language.ENGLISH,
):
    email = email.strip().lower()

    now = timezone.now()

    with transaction.atomic():
        subscriber, created = (
            Subscriber.objects
            .select_for_update()
            .get_or_create(
                email=email,
                defaults={
                    "language": language,
                },
            )
        )

        # Already subscribed.
        if subscriber.can_receive_newsletter:
            return subscriber

        # Prevent repeated confirmation requests.
        if subscriber.confirmation_sent_at:
            elapsed = (
                now - subscriber.confirmation_sent_at
            )

            if elapsed < CONFIRMATION_COOLDOWN:
                return subscriber

        # Prepare a new subscription or resubscription.
        subscriber.language = language

        subscriber.is_active = False
        subscriber.is_confirmed = False

        subscriber.confirmed_at = None

        subscriber.confirmation_token = uuid.uuid4()

        subscriber.confirmation_sent_at = now

        subscriber.save(
            update_fields=[
                "language",
                "is_active",
                "is_confirmed",
                "confirmed_at",
                "confirmation_token",
                "confirmation_sent_at",
                "updated_at",
            ]
        )

        confirmation_token = (
            subscriber.confirmation_token
        )

    # Send outside the database transaction.
    try:
        send_confirmation_email(subscriber)

    except NewsletterEmailError:
        # Allow another attempt if delivery fails,
        # without overwriting a newer subscription request.
        Subscriber.objects.filter(
            pk=subscriber.pk,
            confirmation_token=confirmation_token,
            is_confirmed=False,
        ).update(
            confirmation_sent_at=None,
            updated_at=timezone.now(),
        )

        raise

    logger.info(
        "Newsletter confirmation requested "
        "for subscriber_id=%s",
        subscriber.pk,
    )

    return subscriber


# =========================================================
# CONFIRM SUBSCRIPTION
# =========================================================

@transaction.atomic
def confirm_subscription(token: uuid.UUID):
    try:
        subscriber = (
            Subscriber.objects
            .select_for_update()
            .get(
                confirmation_token=token,
            )
        )

    except Subscriber.DoesNotExist:
        raise InvalidTokenError(
            "Invalid confirmation link."
        )

    if subscriber.is_confirmed:
        raise InvalidTokenError(
            "Invalid confirmation link."
        )

    if not subscriber.confirmation_sent_at:
        raise InvalidTokenError(
            "Invalid confirmation link."
        )

    expiration_date = (
        subscriber.confirmation_sent_at
        + CONFIRMATION_EXPIRATION
    )

    if timezone.now() >= expiration_date:
        raise ExpiredTokenError(
            "Confirmation link has expired."
        )

    subscriber.confirm_subscription()

    logger.info(
        "Newsletter subscription confirmed "
        "for subscriber_id=%s",
        subscriber.pk,
    )

    return subscriber


# =========================================================
# UNSUBSCRIBE
# =========================================================

@transaction.atomic
def unsubscribe(token: uuid.UUID):
    try:
        subscriber = (
            Subscriber.objects
            .select_for_update()
            .get(
                unsubscribe_token=token,
            )
        )

    except Subscriber.DoesNotExist:
        raise InvalidTokenError(
            "Invalid unsubscribe link."
        )

    subscriber.unsubscribe()

    logger.info(
        "Newsletter subscription cancelled "
        "for subscriber_id=%s",
        subscriber.pk,
    )

    return subscriber


# =========================================================
# ACTIVE SUBSCRIBERS
# =========================================================

def get_active_subscribers(language=None):
    queryset = Subscriber.objects.filter(
        is_active=True,
        is_confirmed=True,
    )

    if language:
        queryset = queryset.filter(
            language=language,
        )

    return queryset
