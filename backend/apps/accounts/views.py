"""Authentication endpoints (API docs §2) and admin astrologer accounts."""
from django.conf import settings
from django.utils import timezone
from rest_framework import exceptions, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, AccountSuspended
from apps.common.permissions import IsSuperAdmin

from . import emails
from .media import delete_avatar_file, save_avatar
from .models import EmailToken, User
from .serializers import (
    ChangePasswordSerializer,
    EmailOnlySerializer,
    LoginSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    RegisterSerializer,
    UserSummarySerializer,
    VerifyEmailSerializer,
    AdminAstrologerCreateSerializer,
)
from .tokens import (
    EMAIL_VERIFY_TTL,
    PASSWORD_RESET_TTL,
    consume_token,
    issue_token,
)


def _access_expiry_seconds() -> int:
    return int(
        settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()
    )


def _set_refresh_cookie(response, refresh) -> None:
    response.set_cookie(
        settings.JWT_REFRESH_COOKIE,
        str(refresh),
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path=settings.JWT_REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response) -> None:
    response.delete_cookie(settings.JWT_REFRESH_COOKIE, path=settings.JWT_REFRESH_COOKIE_PATH)


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        raw = issue_token(user, EmailToken.Purpose.EMAIL_VERIFY, EMAIL_VERIFY_TTL)
        emails.send_verification_email(user, raw)
        response = Response(
            {"success": True, "message": "Registered successfully. Please verify your email.", "data": UserSummarySerializer(user).data},
            status=status.HTTP_201_CREATED,
        )
        return response


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = consume_token(
            serializer.validated_data["token"],
            EmailToken.Purpose.EMAIL_VERIFY,
        )
        if token is None:
            raise APIError(
                "This verification link is invalid or has expired.",
                code="INVALID_TOKEN",
            )
        user = token.user
        if not user.is_email_verified:
            user.is_email_verified = True
            user.save(update_fields=["is_email_verified", "updated_at"])
        return Response({"success": True, "message": "Email verified successfully.", "data": {"is_email_verified": True}})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"].lower()).first()
        if user and not user.is_email_verified:
            raw = issue_token(user, EmailToken.Purpose.EMAIL_VERIFY, EMAIL_VERIFY_TTL)
            emails.send_verification_email(user, raw)
        return Response(
            {
                "success": True,
                "message": "If the address exists, a verification email has been sent.",
                "data": None,
            }
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]

        user = User.objects.filter(email=email).first()
        if user is None or not user.check_password(password):
            raise exceptions.AuthenticationFailed("Invalid email or password.")
        if not user.is_active:
            raise AccountSuspended("This account has been suspended. Contact support.")

        user.last_login_at = timezone.now()
        user.save(update_fields=["last_login_at", "updated_at"])

        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "success": True,
                "message": "Logged in successfully.",
                "data": {
                    "access": str(refresh.access_token),
                    "expires_in": _access_expiry_seconds(),
                    "user": UserSummarySerializer(user).data,
                },
            }
        )
        _set_refresh_cookie(response, refresh)
        return response


class RefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE)
        if not raw:
            raise exceptions.AuthenticationFailed(
                "Your session has expired. Please log in again."
            )
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise exceptions.AuthenticationFailed(
                "Your session has expired. Please log in again."
            ) from exc

        data = serializer.validated_data
        response = Response(
            {
                "success": True,
                "message": "Session refreshed.",
                "data": {
                    "access": data["access"],
                    "expires_in": _access_expiry_seconds(),
                },
            }
        )
        if data.get("refresh"):
            _set_refresh_cookie(response, data["refresh"])
        return response


class LogoutView(APIView):
    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class MeView(APIView):
    def get(self, request):
        return Response({"success": True, "message": "OK", "data": MeSerializer(request.user).data})

    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"success": True, "message": "Profile updated successfully.", "data": serializer.data})


class AvatarView(APIView):
    """Upload or remove the profile photo shown for this account."""

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("avatar")
        if upload is None:
            raise APIError(
                "Choose an image file.",
                code="VALIDATION_ERROR",
                errors={"avatar": ["Required."]},
            )
        url = save_avatar(request.user, upload)
        previous = request.user.avatar
        request.user.avatar = url
        request.user.save(update_fields=["avatar", "updated_at"])
        delete_avatar_file(previous)
        audit_record(
            actor=request.user,
            action="user.avatar.upload",
            entity_type="user",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": "Profile photo updated.",
                "data": {"avatar_url": url},
            }
        )

    def delete(self, request):
        previous = request.user.avatar
        request.user.avatar = ""
        request.user.save(update_fields=["avatar", "updated_at"])
        delete_avatar_file(previous)
        audit_record(
            actor=request.user,
            action="user.avatar.remove",
            entity_type="user",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            raise APIError("Current password is incorrect.", code="VALIDATION_ERROR", errors={"current_password": ["Current password is incorrect."]})
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])

        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        response = Response({"success": True, "message": "Password changed successfully.", "data": None})
        _clear_refresh_cookie(response)
        return response


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"].lower()).first()
        if user and user.is_active:
            raw = issue_token(user, EmailToken.Purpose.PASSWORD_RESET, PASSWORD_RESET_TTL)
            emails.send_password_reset_email(user, raw)
        return Response(
            {
                "success": True,
                "message": "If the address exists, a reset email has been sent.",
                "data": None,
            }
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = consume_token(
            serializer.validated_data["token"],
            EmailToken.Purpose.PASSWORD_RESET,
        )
        if token is None:
            raise APIError("This reset link is invalid or has expired.", code="INVALID_TOKEN")
        user = token.user
        user.set_password(serializer.validated_data["new_password"])
        user.is_email_verified = True
        user.save(update_fields=["password", "is_email_verified", "updated_at"])
        return Response({"success": True, "message": "Password updated. Please log in.", "data": None})


# ── Admin-only astrologer account management (FR-AUTH-05) ─────────────────


class AdminAstrologerCreateView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        from apps.astrologers.models import AstrologerProfile
        from apps.astrologers.serializers import AstrologerSelfSerializer

        queryset = AstrologerProfile.objects.select_related("user").all()
        status_filter = request.query_params.get("verification_status")
        if status_filter:
            queryset = queryset.filter(verification_status=status_filter)
        search = request.query_params.get("q")
        if search:
            queryset = queryset.filter(display_name__icontains=search)
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": AstrologerSelfSerializer(queryset, many=True).data,
            }
        )

    def post(self, request):
        from apps.astrologers.models import AstrologerProfile

        serializer = AdminAstrologerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.create_user(
            email=data["email"],
            password=None,
            full_name=data["full_name"],
            phone=(data.get("phone") or "").strip() or None,
            role=User.Role.ASTROLOGER,
        )
        profile = AstrologerProfile.objects.create(
            user=user,
            display_name=(data.get("display_name") or data["full_name"]).strip(),
        )
        raw = issue_token(user, EmailToken.Purpose.PASSWORD_RESET, PASSWORD_RESET_TTL)
        emails.send_astrologer_invite(user, raw)
        audit_record(
            actor=request.user,
            action="astrologer.create",
            entity_type="user",
            entity_id=str(user.id),
            request=request,
            after=UserSummarySerializer(user).data,
        )
        return Response(
            {
                "success": True,
                "message": "Astrologer account created and invite sent.",
                "data": {
                    **UserSummarySerializer(user).data,
                    "profile_id": str(profile.id),
                    "display_name": profile.display_name,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class AdminAstrologerSuspendView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, user_id):
        target = User.objects.filter(pk=user_id, role=User.Role.ASTROLOGER).first()
        if target is None:
            raise APIError("Astrologer not found.", code="NOT_FOUND", errors=None)
        if target.is_active:
            target.is_active = False
            target.save(update_fields=["is_active", "updated_at"])
            audit_record(
                actor=request.user,
                action="user.suspend",
                entity_type="user",
                entity_id=str(target.id),
                request=request,
                before={"is_active": True},
                after={"is_active": False},
            )
        return Response({"success": True, "message": "Astrologer suspended.", "data": UserSummarySerializer(target).data})


class AdminAstrologerActivateView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, user_id):
        target = User.objects.filter(pk=user_id, role=User.Role.ASTROLOGER).first()
        if target is None:
            raise APIError("Astrologer not found.", code="NOT_FOUND")
        if not target.is_active:
            target.is_active = True
            target.save(update_fields=["is_active", "updated_at"])
            audit_record(
                actor=request.user,
                action="user.activate",
                entity_type="user",
                entity_id=str(target.id),
                request=request,
                before={"is_active": False},
                after={"is_active": True},
            )
        return Response({"success": True, "message": "Astrologer activated.", "data": UserSummarySerializer(target).data})


admin_astrologer_create = AdminAstrologerCreateView.as_view()
admin_astrologer_suspend = AdminAstrologerSuspendView.as_view()
admin_astrologer_activate = AdminAstrologerActivateView.as_view()
