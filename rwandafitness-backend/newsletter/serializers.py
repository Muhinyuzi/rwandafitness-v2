
from rest_framework import serializers

from .models import Subscriber


# =========================================================
# SUBSCRIBE
# =========================================================

class SubscribeSerializer(serializers.Serializer):

    email = serializers.EmailField(
        max_length=254,
        required=True,
    )

    language = serializers.ChoiceField(
        choices=Subscriber.Language.choices,
        default=Subscriber.Language.ENGLISH,
    )

    def validate_email(self, value):
        return value.strip().lower()


# =========================================================
# CONFIRM SUBSCRIPTION
# =========================================================

class ConfirmSubscriptionSerializer(serializers.Serializer):

    token = serializers.UUIDField(
        required=True,
    )


# =========================================================
# UNSUBSCRIBE
# =========================================================

class UnsubscribeSerializer(serializers.Serializer):

    token = serializers.UUIDField(
        required=True,
    )


# =========================================================
# SUBSCRIBER
# =========================================================

class SubscriberSerializer(serializers.ModelSerializer):

    can_receive_newsletter = serializers.BooleanField(
        read_only=True,
    )

    class Meta:
        model = Subscriber

        fields = (
            "id",
            "email",
            "language",
            "is_active",
            "is_confirmed",
            "can_receive_newsletter",
            "subscribed_at",
            "confirmed_at",
            "unsubscribed_at",
        )

        read_only_fields = fields


# =========================================================
# NEWSLETTER RESPONSE
# =========================================================

class NewsletterResponseSerializer(serializers.Serializer):

    success = serializers.BooleanField()

    message = serializers.CharField()
