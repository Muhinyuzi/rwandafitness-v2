
from django.core.cache import cache

from drf_spectacular.utils import extend_schema

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from .serializers import (
    SubscribeSerializer,
    ConfirmSubscriptionSerializer,
    UnsubscribeSerializer,
    NewsletterResponseSerializer,
)

from .services import (
    subscribe,
    confirm_subscription,
    unsubscribe,
    InvalidTokenError,
    ExpiredTokenError,
    NewsletterEmailError,
)


# =========================================================
# THROTTLING
# =========================================================

class NewsletterSubscribeThrottle(SimpleRateThrottle):

    scope = "newsletter_subscribe"
    rate = "5/hour"
    cache = cache

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class NewsletterActionThrottle(SimpleRateThrottle):

    scope = "newsletter_action"
    rate = "30/hour"
    cache = cache

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


# =========================================================
# SUBSCRIBE
# =========================================================

class SubscribeAPIView(APIView):

    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    throttle_classes = [
        NewsletterSubscribeThrottle,
    ]

    @extend_schema(
        tags=["Newsletter"],
        summary="Subscribe to the newsletter",
        request=SubscribeSerializer,
        responses={
            200: NewsletterResponseSerializer,
            400: NewsletterResponseSerializer,
            429: NewsletterResponseSerializer,
            503: NewsletterResponseSerializer,
        },
    )
    def post(self, request):

        serializer = SubscribeSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        email = serializer.validated_data["email"]

        language = serializer.validated_data[
            "language"
        ]

        try:
            subscribe(
                email=email,
                language=language,
            )

        except NewsletterEmailError:
            return Response(
                {
                    "success": False,
                    "message": (
                        "Unable to process your subscription "
                        "at the moment. Please try again later."
                    ),
                },
                status=(
                    status.HTTP_503_SERVICE_UNAVAILABLE
                ),
            )

        # Use a generic response to avoid exposing
        # whether an email address is already subscribed.
        return Response(
            {
                "success": True,
                "message": (
                    "If confirmation is required, "
                    "you will receive an email shortly."
                ),
            },
            status=status.HTTP_200_OK,
        )


# =========================================================
# CONFIRM SUBSCRIPTION
# =========================================================

class ConfirmSubscriptionAPIView(APIView):

    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    throttle_classes = [
        NewsletterActionThrottle,
    ]

    @extend_schema(
        tags=["Newsletter"],
        summary="Confirm newsletter subscription",
        request=ConfirmSubscriptionSerializer,
        responses={
            200: NewsletterResponseSerializer,
            400: NewsletterResponseSerializer,
            410: NewsletterResponseSerializer,
            429: NewsletterResponseSerializer,
        },
    )
    def post(self, request):

        serializer = ConfirmSubscriptionSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        token = serializer.validated_data["token"]

        try:
            confirm_subscription(
                token=token,
            )

        except ExpiredTokenError:
            return Response(
                {
                    "success": False,
                    "message": (
                        "Your confirmation link has expired. "
                        "Please subscribe again."
                    ),
                },
                status=status.HTTP_410_GONE,
            )

        except InvalidTokenError:
            return Response(
                {
                    "success": False,
                    "message": (
                        "Invalid or already used "
                        "confirmation link."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": (
                    "Your newsletter subscription "
                    "has been confirmed successfully."
                ),
            },
            status=status.HTTP_200_OK,
        )


# =========================================================
# UNSUBSCRIBE
# =========================================================

class UnsubscribeAPIView(APIView):

    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    throttle_classes = [
        NewsletterActionThrottle,
    ]

    @extend_schema(
        tags=["Newsletter"],
        summary="Unsubscribe from the newsletter",
        request=UnsubscribeSerializer,
        responses={
            200: NewsletterResponseSerializer,
            400: NewsletterResponseSerializer,
            429: NewsletterResponseSerializer,
        },
    )
    def post(self, request):

        serializer = UnsubscribeSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        token = serializer.validated_data["token"]

        try:
            unsubscribe(
                token=token,
            )

        except InvalidTokenError:
            return Response(
                {
                    "success": False,
                    "message": (
                        "Invalid unsubscribe link."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": (
                    "You have successfully unsubscribed "
                    "from the RwandaFitness newsletter."
                ),
            },
            status=status.HTTP_200_OK,
        )
