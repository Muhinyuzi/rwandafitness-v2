from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import PermissionDenied

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):

    model = User

    # =====================================================
    # USER LIST
    # =====================================================

    list_display = (
        "email",
        "full_name",
        "role",
        "is_active",
        "email_verified",
        "is_staff",
    )

    list_filter = (
        "role",
        "is_active",
        "email_verified",
        "is_staff",
        "is_superuser",
    )

    search_fields = (
        "email",
        "full_name",
    )

    ordering = ("email",)

    readonly_fields = (
        "last_login",
    )

    # =====================================================
    # EDIT USER
    # =====================================================

    fieldsets = (
        (
            "Authentication",
            {
                "fields": (
                    "email",
                    "password",
                    "email_verified",
                ),
            },
        ),
        (
            "Personal information",
            {
                "fields": (
                    "full_name",
                    "phone",
                    "role",
                ),
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (
            "Important dates",
            {
                "fields": (
                    "last_login",
                ),
            },
        ),
    )

    # =====================================================
    # CREATE USER
    # =====================================================

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "phone",
                    "role",
                    "password1",
                    "password2",
                    "is_active",
                    "email_verified",
                ),
            },
        ),
    )

    filter_horizontal = (
        "groups",
        "user_permissions",
    )

    # =====================================================
    # SECURITY
    # =====================================================

    def has_add_permission(self, request):

        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):

        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):

        return request.user.is_superuser

    def user_change_password(
        self,
        request,
        id,
        form_url="",
    ):

        if not request.user.is_superuser:
            raise PermissionDenied

        return super().user_change_password(
            request,
            id,
            form_url,
        )