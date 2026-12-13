
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password

from rest_framework import serializers

from .auth_redirect import (
    MAX_REDIRECT_LENGTH,
    MAX_DRAFT_ID_LENGTH,
    validate_auth_redirect,
    validate_auth_draft,
    validate_auth_context,
)


User = get_user_model()


# =========================================================
# AUTHENTICATION CONTEXT SERIALIZER
# =========================================================

class AuthContextSerializer(serializers.Serializer):
    next = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        write_only=True,
        max_length=MAX_REDIRECT_LENGTH,
        trim_whitespace=False,
    )

    draft = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        write_only=True,
        max_length=MAX_DRAFT_ID_LENGTH,
        trim_whitespace=False,
    )

    # =====================================================
    # VALIDATE REDIRECT
    # =====================================================

    def validate_next(self, value):
        if not value:
            return None

        safe_next = validate_auth_redirect(value)

        if safe_next is None:
            raise serializers.ValidationError(
                "Invalid redirect destination."
            )

        return safe_next

    # =====================================================
    # VALIDATE DRAFT ID
    # =====================================================

    def validate_draft(self, value):
        if not value:
            return None

        safe_draft = validate_auth_draft(value)

        if safe_draft is None:
            raise serializers.ValidationError(
                "Invalid guest draft identifier."
            )

        return safe_draft

    # =====================================================
    # VALIDATE AUTHENTICATION CONTEXT
    # =====================================================

    def validate(self, attrs):
        attrs = super().validate(attrs)

        next_path = attrs.get("next")
        draft_id = attrs.get("draft")

        context = validate_auth_context(
            next_path,
            draft_id,
        )

        if draft_id and not context["draft"]:
            raise serializers.ValidationError(
                {
                    "draft": (
                        "A guest draft requires a valid "
                        "contest participation destination."
                    )
                }
            )

        if "next" in attrs:
            attrs["next"] = context["next"]

        if "draft" in attrs:
            attrs["draft"] = context["draft"]

        return attrs


# =========================================================
# REGISTER SERIALIZER
# =========================================================

class RegisterSerializer(
    AuthContextSerializer,
    serializers.ModelSerializer,
):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        validators=[validate_password],
    )

    password_confirm = serializers.CharField(
        write_only=True,
        min_length=8,
    )

    class Meta:
        model = User
        fields = [
            "email",
            "username",
            "full_name",
            "phone",
            "role",
            "password",
            "password_confirm",
            "next",
            "draft",
        ]

    # =====================================================
    # EMAIL
    # =====================================================

    def validate_email(self, value):
        email = value.strip().lower()

        if User.objects.filter(
            email__iexact=email,
        ).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return email

    # =====================================================
    # USERNAME
    # =====================================================

    def validate_username(self, value):
        username = value.strip()

        if len(username) < 3:
            raise serializers.ValidationError(
                "Username must contain at least 3 characters."
            )

        if User.objects.filter(
            username__iexact=username,
        ).exists():
            raise serializers.ValidationError(
                "A user with this username already exists."
            )

        return username

    # =====================================================
    # FULL NAME
    # =====================================================

    def validate_full_name(self, value):
        full_name = value.strip()

        if len(full_name) < 2:
            raise serializers.ValidationError(
                "Full name is too short."
            )

        return full_name

    # =====================================================
    # ROLE
    # =====================================================

    def validate_role(self, value):
        allowed_roles = [
            "coach",
            "client",
        ]

        if value not in allowed_roles:
            raise serializers.ValidationError(
                "Role must be either 'coach' or 'client'."
            )

        return value

    # =====================================================
    # PASSWORD CONFIRMATION
    # =====================================================

    def validate(self, attrs):
        attrs = super().validate(attrs)

        password = attrs.get("password")
        password_confirm = attrs.get("password_confirm")

        if password != password_confirm:
            raise serializers.ValidationError(
                {
                    "password_confirm": (
                        "Passwords do not match."
                    )
                }
            )

        return attrs

    # =====================================================
    # CREATE USER
    # =====================================================

    def create(self, validated_data):
        validated_data.pop("password_confirm")

        # Authentication context is not part
        # of the User database model.

        validated_data.pop("next", None)
        validated_data.pop("draft", None)

        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            **validated_data,
        )

        return user


# =========================================================
# LOGIN SERIALIZER
# =========================================================

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password")

        if not email or not password:
            raise serializers.ValidationError(
                "Email and password are required."
            )

        user = authenticate(
            request=self.context.get("request"),
            username=email,
            password=password,
        )

        if not user:
            raise serializers.ValidationError(
                "Invalid email or password."
            )

        if not user.is_active:
            raise serializers.ValidationError(
                "This account is inactive."
            )

        attrs["email"] = email
        attrs["user"] = user

        return attrs


# =========================================================
# ME SERIALIZER
# =========================================================

class MeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User

        fields = [
            "id",
            "email",
            "username",
            "full_name",
            "phone",
            "role",
            "is_active",
            "email_verified",
            "created_at",
        ]


# =========================================================
# FORGOT PASSWORD SERIALIZER
# =========================================================

class ForgotPasswordSerializer(AuthContextSerializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


# =========================================================
# RESET PASSWORD SERIALIZER
# =========================================================

class ResetPasswordSerializer(AuthContextSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        validators=[validate_password],
        trim_whitespace=False,
    )

    password_confirm = serializers.CharField(
        write_only=True,
        min_length=8,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        password = attrs.get("password")
        password_confirm = attrs.get("password_confirm")

        if password != password_confirm:
            raise serializers.ValidationError(
                {
                    "password_confirm": (
                        "Passwords do not match."
                    )
                }
            )

        return attrs
