
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.shortcuts import redirect
from django.urls import reverse

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    inline_serializer,
)

from rest_framework import (
    generics,
    permissions,
    serializers,
    status,
)

from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.views import APIView

from .auth_redirect import (
    append_auth_context,
    validate_auth_context,
)

from .models import (
    EmailVerificationToken,
    PasswordResetToken,
)

from .serializers import (
    ForgotPasswordSerializer,
    LoginSerializer,
    MeSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
)


User = get_user_model()


# =========================================================
# SWAGGER RESPONSE SERIALIZERS
# =========================================================

LoginResponseSerializer = inline_serializer(
    name="LoginResponse",
    fields={
        "token": serializers.CharField(),
        "user": MeSerializer(),
    },
)

RegisterResponseSerializer = inline_serializer(
    name="RegisterResponse",
    fields={
        "detail": serializers.CharField(),
        "user": MeSerializer(),
    },
)

ResetPasswordResponseSerializer = inline_serializer(
    name="ResetPasswordResponse",
    fields={
        "detail": serializers.CharField(),
        "next": serializers.CharField(
            allow_null=True,
        ),
        "draft": serializers.CharField(
            allow_null=True,
        ),
    },
)


# =========================================================
# FRONTEND URL
# =========================================================

def get_frontend_url() -> str:
    return getattr(
        settings,
        "FRONTEND_URL",
        "http://localhost:3000",
    ).rstrip("/")


# =========================================================
# REGISTER
# =========================================================

class RegisterAPIView(generics.CreateAPIView):
    authentication_classes = []

    serializer_class = RegisterSerializer

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
            400: OpenApiResponse(
                description=(
                    "Invalid registration data or "
                    "authentication context."
                ),
            ),
        },
    )
    def create(
        self,
        request,
        *args,
        **kwargs,
    ):
        serializer = self.get_serializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        # Capture the authentication context before
        # saving the user.

        context = validate_auth_context(
            serializer.validated_data.get("next"),
            serializer.validated_data.get("draft"),
        )

        user = serializer.save()

        user.email_verified = False
        user.is_active = False

        user.save(
            update_fields=[
                "email_verified",
                "is_active",
            ],
        )

        verification_token, _ = (
            EmailVerificationToken.objects.get_or_create(
                user=user,
            )
        )

        # Build the backend verification URL.

        verify_url = request.build_absolute_uri(
            reverse(
                "api-verify-email",
                kwargs={
                    "token": verification_token.token,
                },
            ),
        )

        # Preserve the contest destination and
        # anonymous draft identifier.

        verify_url = append_auth_context(
            verify_url,
            context["next"],
            context["draft"],
        )

        send_mail(
            subject=(
                "Verify your RwandaFitness account"
            ),
            message=(
                f"Hi {user.full_name},\n\n"
                "Welcome to RwandaFitness.\n\n"
                "Please verify your email address "
                "by clicking this link:\n\n"
                f"{verify_url}\n\n"
                "This link expires in 24 hours.\n\n"
                "RwandaFitness Team"
            ),
            from_email=(
                settings.DEFAULT_FROM_EMAIL
            ),
            recipient_list=[
                user.email,
            ],
            fail_silently=False,
        )

        return Response(
            {
                "detail": (
                    "Account created successfully. "
                    "Please check your email to "
                    "verify your account."
                ),
                "user": MeSerializer(
                    user,
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


# =========================================================
# VERIFY EMAIL
# =========================================================

class VerifyEmailAPIView(APIView):
    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=None,
        parameters=[
            OpenApiParameter(
                name="next",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Optional internal contest destination."
                ),
            ),
            OpenApiParameter(
                name="draft",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Optional anonymous quiz draft UUID. "
                    "Requires a contest participation destination."
                ),
            ),
        ],
        responses={
            302: OpenApiResponse(
                description=(
                    "Email verified successfully. "
                    "Redirects to the frontend."
                ),
            ),
            400: OpenApiResponse(
                description=(
                    "Invalid or expired verification link."
                ),
            ),
        },
    )
    def get(
        self,
        request,
        token,
    ):
        context = validate_auth_context(
            request.query_params.get("next"),
            request.query_params.get("draft"),
        )

        try:
            verification_token = (
                EmailVerificationToken.objects.get(
                    token=token,
                )
            )

        except EmailVerificationToken.DoesNotExist:
            return Response(
                {
                    "detail": (
                        "Invalid verification link."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if verification_token.is_expired():
            verification_token.delete()

            return Response(
                {
                    "detail": (
                        "Verification link has expired."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = verification_token.user

        user.email_verified = True
        user.is_active = True

        user.save(
            update_fields=[
                "email_verified",
                "is_active",
            ],
        )

        verification_token.delete()

        # Preserve the existing frontend route.

        verified_url = (
            f"{get_frontend_url()}/email-verified"
        )

        verified_url = append_auth_context(
            verified_url,
            context["next"],
            context["draft"],
        )

        return redirect(verified_url)


# =========================================================
# LOGIN
# =========================================================

class LoginAPIView(APIView):
    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: LoginResponseSerializer,
            400: OpenApiResponse(
                description=(
                    "Invalid email or password."
                ),
            ),
            403: OpenApiResponse(
                description=(
                    "Email address has not been verified."
                ),
            ),
        },
    )
    def post(
        self,
        request,
    ):
        serializer = LoginSerializer(
            data=request.data,
            context={
                "request": request,
            },
        )

        serializer.is_valid(
            raise_exception=True,
        )

        user = serializer.validated_data[
            "user"
        ]

        if not user.email_verified:
            return Response(
                {
                    "detail": (
                        "Please verify your email "
                        "before logging in."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        token, _ = Token.objects.get_or_create(
            user=user,
        )

        return Response(
            {
                "token": token.key,
                "user": MeSerializer(
                    user,
                ).data,
            },
            status=status.HTTP_200_OK,
        )


# =========================================================
# CURRENT USER
# =========================================================

class MeAPIView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
    ]

    @extend_schema(
        responses={
            200: MeSerializer,
        },
    )
    def get(
        self,
        request,
    ):
        serializer = MeSerializer(
            request.user,
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


# =========================================================
# FORGOT PASSWORD
# =========================================================

class ForgotPasswordAPIView(APIView):
    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=ForgotPasswordSerializer,
        responses={
            200: OpenApiResponse(
                description=(
                    "If the email exists, a reset "
                    "link has been sent."
                ),
            ),
            400: OpenApiResponse(
                description=(
                    "Invalid request or "
                    "authentication context."
                ),
            ),
        },
    )
    def post(
        self,
        request,
    ):
        serializer = ForgotPasswordSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        email = serializer.validated_data[
            "email"
        ]

        context = validate_auth_context(
            serializer.validated_data.get("next"),
            serializer.validated_data.get("draft"),
        )

        user = User.objects.filter(
            email__iexact=email,
        ).first()

        if user:
            reset_token, _ = (
                PasswordResetToken.objects.get_or_create(
                    user=user,
                )
            )

            reset_url = (
                f"{get_frontend_url()}/reset-password/"
                f"{reset_token.token}"
            )

            # Preserve the contest participation context
            # throughout the password recovery flow.

            reset_url = append_auth_context(
                reset_url,
                context["next"],
                context["draft"],
            )

            send_mail(
                subject=(
                    "Reset your RwandaFitness "
                    "password"
                ),
                message=(
                    f"Hello {user.full_name},\n\n"
                    "We received a request to reset "
                    "your password.\n\n"
                    "Click the link below:\n\n"
                    f"{reset_url}\n\n"
                    "This link expires in 24 hours."
                    "\n\n"
                    "If you didn't request this, "
                    "simply ignore this email."
                ),
                from_email=(
                    settings.DEFAULT_FROM_EMAIL
                ),
                recipient_list=[
                    user.email,
                ],
                fail_silently=False,
            )

        return Response(
            {
                "detail": (
                    "If this email exists, a reset "
                    "link has been sent."
                ),
            },
            status=status.HTTP_200_OK,
        )


# =========================================================
# RESET PASSWORD
# =========================================================

class ResetPasswordAPIView(APIView):
    authentication_classes = []

    permission_classes = [
        permissions.AllowAny,
    ]

    @extend_schema(
        request=ResetPasswordSerializer,
        responses={
            200: ResetPasswordResponseSerializer,
            400: OpenApiResponse(
                description=(
                    "Invalid or expired reset link, "
                    "password or authentication context."
                ),
            ),
        },
    )
    def post(
        self,
        request,
        token,
    ):
        serializer = ResetPasswordSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        context = validate_auth_context(
            serializer.validated_data.get("next"),
            serializer.validated_data.get("draft"),
        )

        try:
            reset_token = (
                PasswordResetToken.objects.get(
                    token=token,
                )
            )

        except PasswordResetToken.DoesNotExist:
            return Response(
                {
                    "detail": (
                        "Invalid reset link."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if reset_token.is_expired():
            reset_token.delete()

            return Response(
                {
                    "detail": (
                        "Reset link has expired."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = reset_token.user

        user.set_password(
            serializer.validated_data[
                "password"
            ],
        )

        user.save()

        # Invalidate the existing DRF authentication
        # token after changing the password.

        Token.objects.filter(
            user=user,
        ).delete()

        reset_token.delete()

        return Response(
            {
                "detail": (
                    "Password updated successfully."
                ),
                "next": context["next"],
                "draft": context["draft"],
            },
            status=status.HTTP_200_OK,
        )
