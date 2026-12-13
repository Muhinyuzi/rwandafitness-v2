from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError

from .models import Notification


# =========================================================
# PROTECTED NOTIFICATION TYPES
# =========================================================

PROTECTED_NOTIFICATION_TYPES = frozenset({
    "contest_participation",
    "contest_closed",
    "contest_winner",
    "contest_winner_disqualified",
    "contest_results",
    "contest_prize_delivered",
})


# =========================================================
# PROTECTION HELPER
# =========================================================

def is_protected_notification(
    notification: Notification,
) -> bool:

    return bool(
        notification.deduplication_key
        or notification.notification_type
        in PROTECTED_NOTIFICATION_TYPES
    )


# =========================================================
# NOTIFICATION ADMIN FORM
# =========================================================

class NotificationAdminForm(forms.ModelForm):

    class Meta:

        model = Notification

        fields = "__all__"

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        notification_type_field = self.fields.get(
            "notification_type",
        )

        if notification_type_field is not None:

            notification_type_field.choices = [
                (value, label)
                for value, label in Notification.TYPE_CHOICES
                if value not in PROTECTED_NOTIFICATION_TYPES
            ]

    def clean_notification_type(self):

        notification_type = self.cleaned_data[
            "notification_type"
        ]

        if notification_type in PROTECTED_NOTIFICATION_TYPES:

            raise ValidationError(
                "Contest notifications must be generated "
                "by the contest services.",
                code="protected_notification_type",
            )

        return notification_type


# =========================================================
# NOTIFICATION ADMIN
# =========================================================

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    form = NotificationAdminForm

    list_display = (
        "id",
        "user",
        "notification_type",
        "title",
        "is_read",
        "created_at",
        "read_at",
    )

    list_filter = (
        "notification_type",
        "is_read",
        "created_at",
    )

    search_fields = (
        "user__email",
        "user__full_name",
        "title",
        "message",
        "deduplication_key",
    )

    readonly_fields = (
        "deduplication_key",
        "created_at",
        "read_at",
    )

    list_select_related = (
        "user",
    )

    raw_id_fields = (
        "user",
    )

    date_hierarchy = "created_at"

    ordering = (
        "-created_at",
        "-id",
    )

    list_per_page = 50

    fieldsets = (

        (
            "Recipient",
            {
                "fields": (
                    "user",
                ),
            },
        ),

        (
            "Notification content",
            {
                "fields": (
                    "notification_type",
                    "title",
                    "message",
                    "link",
                ),
            },
        ),

        (
            "Read status",
            {
                "fields": (
                    "is_read",
                    "read_at",
                ),
            },
        ),

        (
            "System information",
            {
                "fields": (
                    "deduplication_key",
                    "created_at",
                ),
                "classes": ("collapse",),
            },
        ),

    )

    # =====================================================
    # PROTECT NOTIFICATION CHANGES
    # =====================================================

    def has_change_permission(
        self,
        request,
        obj=None,
    ):

        if (
            obj is not None
            and is_protected_notification(obj)
        ):

            return False

        return super().has_change_permission(
            request,
            obj,
        )

    # =====================================================
    # PROTECT NOTIFICATION DELETION
    # =====================================================

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):

        if (
            obj is not None
            and is_protected_notification(obj)
        ):

            return False

        return super().has_delete_permission(
            request,
            obj,
        )

    # =====================================================
    # PROTECT NOTIFICATION SAVING
    # =====================================================

    def save_model(
        self,
        request,
        obj,
        form,
        change,
    ):

        # Never allow manual creation or conversion
        # into an automated contest notification.

        if is_protected_notification(obj):

            raise PermissionDenied(
                "Automated notifications cannot be "
                "created or modified manually."
            )

        # Recheck the original database record.
        # Do not rely exclusively on submitted form data.

        if change:

            original = (
                Notification.objects
                .filter(pk=obj.pk)
                .first()
            )

            if original is None:

                raise PermissionDenied(
                    "The original notification "
                    "could not be found."
                )

            if is_protected_notification(original):

                raise PermissionDenied(
                    "Protected notifications "
                    "cannot be modified."
                )

        super().save_model(
            request,
            obj,
            form,
            change,
        )

    # =====================================================
    # DISABLE BULK DELETION
    # =====================================================

    def get_actions(
        self,
        request,
    ):

        actions = super().get_actions(
            request,
        )

        actions.pop(
            "delete_selected",
            None,
        )

        return actions