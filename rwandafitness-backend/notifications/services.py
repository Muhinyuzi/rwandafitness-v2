from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Notification


# =========================================================
# NOTIFICATION VALIDATION
# =========================================================

def validate_notification_data(
    *,
    user,
    notification_type: str,
    title: str,
    message: str,
    link: str,
    deduplication_key: str | None,
) -> None:

    if user is None or not user.pk:

        raise ValidationError(
            "A valid notification recipient is required.",
            code="invalid_recipient",
        )

    if not user.is_active:

        raise ValidationError(
            "The notification recipient is inactive.",
            code="inactive_recipient",
        )

    valid_types = {
        value
        for value, label in Notification.TYPE_CHOICES
    }

    if notification_type not in valid_types:

        raise ValidationError(
            "Invalid notification type.",
            code="invalid_notification_type",
        )

    if not title or len(title) > 255:

        raise ValidationError(
            "The notification title must contain "
            "between 1 and 255 characters.",
            code="invalid_notification_title",
        )

    if len(link) > 500:

        raise ValidationError(
            "The notification link cannot exceed "
            "500 characters.",
            code="invalid_notification_link",
        )

    # Only internal application links are accepted.
    if link and (
        not link.startswith("/")
        or link.startswith("//")
        or "\\" in link
        or any(ord(char) < 32 for char in link)
    ):

        raise ValidationError(
            "The notification link must be an internal path.",
            code="invalid_notification_link",
        )

    if deduplication_key and len(deduplication_key) > 255:

        raise ValidationError(
            "The deduplication key cannot exceed "
            "255 characters.",
            code="invalid_deduplication_key",
        )


# =========================================================
# CREATE NOTIFICATION
# =========================================================

@transaction.atomic
def create_notification(
    *,
    user,
    notification_type: str = "system",
    title: str,
    message: str = "",
    link: str = "",
    deduplication_key: str | None = None,
) -> tuple[Notification, bool]:

    title = title.strip()

    message = message.strip()

    link = link.strip()

    if deduplication_key is not None:

        deduplication_key = (
            deduplication_key.strip() or None
        )

    validate_notification_data(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
        link=link,
        deduplication_key=deduplication_key,
    )

    notification_data = {
        "user": user,
        "notification_type": notification_type,
        "title": title,
        "message": message,
        "link": link,
    }

    # -----------------------------------------------------
    # STANDARD NOTIFICATION
    # -----------------------------------------------------

    if deduplication_key is None:

        notification = Notification.objects.create(
            **notification_data,
        )

        return notification, True

    # -----------------------------------------------------
    # IDEMPOTENT NOTIFICATION
    # -----------------------------------------------------

    notification, created = (
        Notification.objects.get_or_create(
            deduplication_key=deduplication_key,
            defaults=notification_data,
        )
    )

    # Protect against accidental reuse of a key
    # for a different recipient or notification type.

    if (
        notification.user_id != user.pk
        or notification.notification_type
        != notification_type
    ):

        raise ValidationError(
            "The deduplication key is already associated "
            "with another notification.",
            code="notification_key_conflict",
        )

    return notification, created