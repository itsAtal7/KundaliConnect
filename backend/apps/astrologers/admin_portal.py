"""Super Admin astrologer directory for the admin portal."""
from django.db.models import Q
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import record as audit_record
from apps.common.permissions import IsSuperAdmin

from .models import AstrologerProfile


class AdminAstrologerProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)

    class Meta:
        model = AstrologerProfile
        fields = (
            "id",
            "display_name",
            "slug",
            "full_name",
            "email",
            "verification_status",
            "experience_years",
            "rating_avg",
            "rating_count",
            "is_accepting_bookings",
            "is_active",
            "created_at",
        )
        read_only_fields = fields


class AdminAstrologerProfileViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = AdminAstrologerProfileSerializer
    queryset = AstrologerProfile.objects.select_related("user").order_by("-created_at")

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        status = params.get("verification_status")
        if status:
            queryset = queryset.filter(verification_status=status)
        search = params.get("q")
        if search:
            queryset = queryset.filter(
                Q(display_name__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
            )
        return queryset

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        profile = self.get_object()
        before = profile.verification_status
        profile.verification_status = AstrologerProfile.Verification.VERIFIED
        profile.save(update_fields=["verification_status", "updated_at"])
        audit_record(
            actor=request.user,
            action="astrologer.verify",
            entity_type="astrologer_profile",
            entity_id=str(profile.id),
            request=request,
            before={"verification_status": before},
            after={"verification_status": profile.verification_status},
        )
        return Response(
            {
                "success": True,
                "message": "Astrologer verified.",
                "data": AdminAstrologerProfileSerializer(profile).data,
            }
        )
