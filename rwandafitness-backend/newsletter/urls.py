from django.urls import path

from .views import (
    SubscribeAPIView,
    ConfirmSubscriptionAPIView,
    UnsubscribeAPIView,
)


app_name = "newsletter"


urlpatterns = [
    path(
        "subscribe/",
        SubscribeAPIView.as_view(),
        name="subscribe",
    ),
    path(
        "confirm/",
        ConfirmSubscriptionAPIView.as_view(),
        name="confirm",
    ),
    path(
        "unsubscribe/",
        UnsubscribeAPIView.as_view(),
        name="unsubscribe",
    ),
]