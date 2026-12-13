"""Super Admin user directory for the admin portal.

The API path stays under ``/api/v1/admin/``; the SPA admin portal uses it.
"""
from django.db.models import Q
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit.services import record as audit_record
from apps.common.permissions import IsSuperAdmin

from . import emails
from .models import EmailToken, User
from .tokens import EMAIL_VERIFY_TTL, issue_token


def _send_verification(user) -> bool:
    """Email a fresh verification link; False when already verified."""
    if user.is_email_verified:
        return False
    raw = issue_token(user, EmailToken.Purpose.EMAIL_VERIFY, EMAIL_VERIFY_TTL)
    emails.send_verification_email(user, raw)
    return True


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "role",
            "is_active",
            "is_email_verified",
            "created_at",
            "last_login_at",
        )
        read_only_fields = fields


class AdminUserCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=16, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=["CUSTOMER", "ASTROLOGER", "SUPER_ADMIN"])
    password = serializers.CharField(min_length=8, max_length=128, write_only=True)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise ValidationError("An account with this email already exists.")
        return value


class AdminUserViewSet(viewsets.ReadOnlyModelViewSet):
    """List and suspend/activate accounts; platform settings live elsewhere."""

    permission_classes = [IsSuperAdmin]
    serializer_class = AdminUserSerializer
    queryset = User.objects.all().order_by("-created_at")

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        role = params.get("role")
        if role:
            queryset = queryset.filter(role=role)
        search = params.get("q")
        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search) | Q(email__icontains=search)
            )
        active = params.get("is_active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return queryset

    def create(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            full_name=data["full_name"],
            phone=(data.get("phone") or "").strip() or None,
            role=data["role"],
        )
        if user.role == User.Role.ASTROLOGER:
            # The profile makes the astrologer portal usable right away.
            from apps.astrologers.models import AstrologerProfile

            AstrologerProfile.objects.create(
                user=user, display_name=user.full_name.strip() or user.email
            )
        email_sent = False
        try:
            email_sent = _send_verification(user)
        except Exception:  # a mail outage must not undo the account
            email_sent = False
        audit_record(
            actor=request.user,
            action="user.create",
            entity_type="user",
            entity_id=str(user.id),
            request=request,
            after={"email": user.email, "role": user.role},
        )
        return Response(
            {
                "success": True,
                "message": (
                    "User created and a verification email was sent."
                    if email_sent
                    else "User created."
                ),
                "data": AdminUserSerializer(user).data,
            },
            status=201,
        )

    @action(detail=True, methods=["post"], url_path="send-verification")
    def send_verification(self, request, pk=None):
        user = self.get_object()
        if user.is_email_verified:
            return Response(
                {
                    "success": True,
                    "message": "This email is already verified.",
                    "data": AdminUserSerializer(user).data,
                }
            )
        try:
            _send_verification(user)
        except Exception:
            raise ValidationError(
                {"detail": "The verification email could not be sent."}
            )
        return Response(
            {
                "success": True,
                "message": f"Verification email sent to {user.email}.",
                "data": AdminUserSerializer(user).data,
            }
        )

    def _set_active(self, request, value, action_name, past_tense):
        user = self.get_object()
        if user.pk == request.user.pk:
            raise ValidationError({"detail": "You cannot change your own status."})
        before = user.is_active
        user.is_active = value
        user.save(update_fields=["is_active", "updated_at"])
        audit_record(
            actor=request.user,
            action=action_name,
            entity_type="user",
            entity_id=str(user.id),
            request=request,
            before={"is_active": before},
            after={"is_active": value},
        )
        return Response(
            {
                "success": True,
                "message": f"Account {past_tense}.",
                "data": AdminUserSerializer(user).data,
            }
        )

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        return self._set_active(request, False, "user.suspend", "suspended")

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(request, True, "user.activate", "activated")
