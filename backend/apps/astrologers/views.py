from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, NotFound, PermissionDenied
from apps.common.permissions import IsAstrologer

from .models import AstrologerAvailability, AstrologerException, AstrologerProfile
from .serializers import (
    AstrologerAvailabilitySerializer,
    AstrologerDetailSerializer,
    AstrologerExceptionSerializer,
    AstrologerSelfSerializer,
    AstrologerSummarySerializer,
)

PUBLIC_PROFILE_QUERYSET = AstrologerProfile.objects.filter(
    verification_status=AstrologerProfile.Verification.VERIFIED,
    user__is_active=True,
).select_related("user")


class AstrologerViewSet(viewsets.ReadOnlyModelViewSet):
    """Public directory (BR-014, BR-020): verified, active astrologers only."""

    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_serializer_class(self):
        if self.action == "retrieve":
            return AstrologerDetailSerializer
        return AstrologerSummarySerializer

    def get_queryset(self):
        queryset = PUBLIC_PROFILE_QUERYSET
        params = self.request.query_params

        category = params.get("category")
        if category:
            queryset = queryset.filter(
                services__category__slug=category,
                services__is_active=True,
                services__deleted_at__isnull=True,
            ).distinct()

        language = params.get("language")
        mode = params.get("mode")
        if language or mode:
            # JSON array lookups differ across backends (SQLite has no
            # ``contains``), so filter the small public directory in Python.
            matching = [
                profile.id
                for profile in queryset
                if (not language or language in (profile.languages or []))
                and (not mode or mode in (profile.consultation_modes or []))
            ]
            queryset = queryset.filter(id__in=matching)

        search = params.get("q")
        if search:
            queryset = queryset.filter(
                Q(display_name__icontains=search) | Q(bio__icontains=search)
            )

        ordering = params.get("ordering")
        if ordering in {"rating_avg", "-rating_avg", "experience_years", "-experience_years", "display_name"}:
            queryset = queryset.order_by(ordering)
        return queryset


class MyProfileView(APIView):
    permission_classes = [IsAstrologer]

    def _profile(self, request):
        profile, _ = AstrologerProfile.objects.get_or_create(
            user=request.user,
            defaults={"display_name": request.user.full_name},
        )
        return profile

    def get(self, request):
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": AstrologerSelfSerializer(self._profile(request)).data,
            }
        )

    def patch(self, request):
        profile = self._profile(request)
        serializer = AstrologerSelfSerializer(
            profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profile updated successfully.",
                "data": serializer.data,
            }
        )


class _OwnedAstrologerViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAstrologer]

    def get_astrologer(self):
        profile, _ = AstrologerProfile.objects.get_or_create(
            user=self.request.user,
            defaults={"display_name": self.request.user.full_name},
        )
        return profile

    def get_queryset(self):
        return self.queryset_model.objects.filter(astrologer=self.get_astrologer())

    def perform_create(self, serializer):
        serializer.save(astrologer=self.get_astrologer())


class AvailabilityViewSet(_OwnedAstrologerViewSet):
    queryset_model = AstrologerAvailability
    serializer_class = AstrologerAvailabilitySerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["astrologer"] = self.get_astrologer()
        return context


class ExceptionViewSet(_OwnedAstrologerViewSet):
    queryset_model = AstrologerException
    serializer_class = AstrologerExceptionSerializer


class AstrologerSlotsView(APIView):
    """Available slots for one service on one date, in the astrologer's timezone."""

    permission_classes = [AllowAny]

    def get(self, request, slug):
        from apps.consultations.models import ConsultationService
        from apps.consultations.services import generate_slots

        profile = PUBLIC_PROFILE_QUERYSET.filter(slug=slug).first()
        if profile is None:
            raise NotFound("Astrologer not found.")

        service_id = request.query_params.get("service")
        date_text = request.query_params.get("date")
        if not service_id or not date_text:
            raise APIError(
                "Both service and date are required.",
                code="VALIDATION_ERROR",
                errors={
                    "service": ["Required."] if not service_id else [],
                    "date": ["Required."] if not date_text else [],
                },
            )
        try:
            from datetime import date as date_cls

            target_date = date_cls.fromisoformat(date_text)
        except ValueError as exc:
            raise APIError(
                "Date must be YYYY-MM-DD.",
                code="VALIDATION_ERROR",
                errors={"date": ["Use YYYY-MM-DD."]},
            ) from exc

        service = ConsultationService.objects.filter(
            pk=service_id,
            astrologer=profile,
            is_active=True,
            deleted_at__isnull=True,
        ).select_related("category").first()
        if service is None:
            raise NotFound("Consultation service not found.")

        slots = generate_slots(profile, service, target_date)
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "date": target_date.isoformat(),
                    "timezone": profile.timezone,
                    "service_id": str(service.id),
                    "slots": slots,
                },
            }
        )


class AdminAstrologerVerifyView(APIView):
    permission_classes = []

    def post(self, request, astrologer_id):
        from apps.common.permissions import IsSuperAdmin

        if not IsSuperAdmin().has_permission(request, self):
            raise PermissionDenied()

        profile = AstrologerProfile.objects.filter(pk=astrologer_id).first()
        if profile is None:
            raise NotFound("Astrologer not found.")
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
                "data": AstrologerSelfSerializer(profile).data,
            }
        )
