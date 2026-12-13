import os

from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.audit.services import record as audit_record
from apps.common.exceptions import (
    APIError,
    BusinessRuleViolation,
    NotFound,
    PermissionDenied,
)
from apps.common.permissions import (
    IsAstrologerOrAdmin,
    IsSuperAdmin,
    IsVerifiedCustomer,
)

from .models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
    KundaliDetail,
)
from .reports import report_download_path, verify_report_token
from .serializers import (
    BookingCreateSerializer,
    BookingRescheduleSerializer,
    BookingDetailSerializer,
    BookingListSerializer,
    ConsultationCategorySerializer,
    ConsultationServiceSerializer,
    ConsultationServiceWriteSerializer,
    KundaliSerializer,
)
from .services import (
    cancel_booking,
    create_booking,
    reschedule_booking,
    transition_booking,
)


class ConsultationCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = ConsultationCategorySerializer
    queryset = ConsultationCategory.objects.filter(is_active=True)
    pagination_class = None


class ConsultationServiceViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAstrologerOrAdmin()]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return ConsultationServiceWriteSerializer
        return ConsultationServiceSerializer

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        if (
            params.get("mine") in {"1", "true"}
            and user.is_authenticated
            and user.role in {User.Role.ASTROLOGER, User.Role.SUPER_ADMIN}
        ):
            # Portal view: include paused services so the owner can manage them.
            queryset = ConsultationService.objects.filter(
                deleted_at__isnull=True
            ).select_related("astrologer", "category")
            if user.role == User.Role.ASTROLOGER:
                queryset = queryset.filter(astrologer__user=user)
            return queryset

        queryset = (
            ConsultationService.objects.filter(
                is_active=True, deleted_at__isnull=True
            )
            .select_related("astrologer", "category")
        )
        if user.is_authenticated and self.request.method not in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            if user.is_super_admin:
                return ConsultationService.objects.filter(deleted_at__isnull=True)
            return ConsultationService.objects.filter(
                astrologer__user=user, deleted_at__isnull=True
            )

        category = params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)
        astrologer = params.get("astrologer")
        if astrologer:
            queryset = queryset.filter(astrologer__slug=astrologer)
        mode = params.get("mode")
        if mode:
            queryset = queryset.filter(mode=mode)
        search = params.get("q")
        if search:
            queryset = queryset.filter(title__icontains=search)
        return queryset

    def _astrologer_for_write(self):
        user = self.request.user
        if user.role == User.Role.ASTROLOGER:
            profile, _ = AstrologerProfile.objects.get_or_create(
                user=user, defaults={"display_name": user.full_name}
            )
            return profile
        astrologer_id = self.request.data.get("astrologer_id")
        if not astrologer_id:
            raise APIError(
                "astrologer_id is required when the admin creates a service.",
                code="VALIDATION_ERROR",
                errors={"astrologer_id": ["Required."]},
            )
        profile = AstrologerProfile.objects.filter(pk=astrologer_id).first()
        if profile is None:
            raise APIError("Astrologer not found.", code="NOT_FOUND")
        return profile

    def perform_create(self, serializer):
        serializer.save(astrologer=self._astrologer_for_write())

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.deleted_at = timezone.now()
        instance.is_active = False
        instance.save(update_fields=["deleted_at", "is_active", "updated_at"])
        audit_record(
            actor=request.user,
            action="consultation_service.delete",
            entity_type="consultation_service",
            entity_id=str(instance.id),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConsultationBookingViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]
    lookup_field = "pk"

    def get_permissions(self):
        if self.action == "create":
            return [IsVerifiedCustomer()]
        if (
            self.action == "report"
            and self.request.method == "GET"
            and self.request.query_params.get("token")
        ):
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "list":
            return BookingListSerializer
        if self.action == "create":
            return BookingCreateSerializer
        return BookingDetailSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = ConsultationBooking.objects.select_related(
            "astrologer", "customer", "service"
        )
        if user.role == User.Role.SUPER_ADMIN:
            pass
        elif user.role == User.Role.ASTROLOGER:
            pass  # Shared visibility for all astrologers (PERMISSIONS §2).
        else:
            queryset = queryset.filter(customer=user)

        params = self.request.query_params
        status_filter = params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        mode = params.get("mode")
        if mode:
            queryset = queryset.filter(mode=mode)
        date_from = params.get("from")
        if date_from:
            queryset = queryset.filter(starts_at__date__gte=date_from)
        date_to = params.get("to")
        if date_to:
            queryset = queryset.filter(starts_at__date__lte=date_to)
        return queryset

    def _detail(self, booking, request):
        return BookingDetailSerializer(booking, context={"request": request}).data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, payment_intent = create_booking(request.user, serializer.validated_data)
        data = self._detail(booking, request)
        data["payment"] = payment_intent
        return Response(
            {
                "success": True,
                "message": "Slot held. Complete payment to confirm your booking.",
                "data": data,
            },
            status=status.HTTP_201_CREATED,
        )

    def _ensure_assigned(self, booking, request):
        if request.user.role == User.Role.SUPER_ADMIN:
            return
        if (
            request.user.role == User.Role.ASTROLOGER
            and booking.astrologer.user_id == request.user.id
        ):
            return
        raise PermissionDenied("This booking is assigned to another astrologer.")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if request.user.role == User.Role.ASTROLOGER:
            self._ensure_assigned(booking, request)
        elif request.user.role == User.Role.CUSTOMER and booking.customer_id != request.user.id:
            raise NotFound("Booking not found.")

        booking = cancel_booking(
            booking,
            actor=request.user,
            reason=request.data.get("reason", ""),
            enforce_window=request.user.role == User.Role.CUSTOMER,
        )
        return Response(
            {
                "success": True,
                "message": "Booking cancelled.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        booking = self.get_object()
        if request.user.role == User.Role.ASTROLOGER:
            self._ensure_assigned(booking, request)
        elif (
            request.user.role == User.Role.CUSTOMER
            and booking.customer_id != request.user.id
        ):
            raise NotFound("Booking not found.")

        serializer = BookingRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = reschedule_booking(
            booking,
            new_slot_id=serializer.validated_data["new_slot_id"],
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(
            {
                "success": True,
                "message": "Booking rescheduled.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["get", "post"], url_path="report")
    def report(self, request, pk=None):
        if request.method == "POST":
            return self._upload_report(request, pk)
        return self._download_report(request, pk)

    def _upload_report(self, request, pk):
        from apps.notifications.services import notify

        booking = self.get_object()
        self._ensure_assigned(booking, request)
        if booking.mode != "REPORT":
            raise BusinessRuleViolation(
                "Reports can only be uploaded for report-mode consultations.",
                code="INVALID_REPORT_MODE",
            )
        if booking.status not in {
            ConsultationBooking.Status.CONFIRMED,
            ConsultationBooking.Status.IN_PROGRESS,
            ConsultationBooking.Status.COMPLETED,
        }:
            raise BusinessRuleViolation(
                "Upload is only possible for an active or completed consultation.",
                code="BOOKING_NOT_ACTIVE",
            )
        upload = request.FILES.get("file")
        if upload is None:
            raise APIError(
                "Attach the report as a PDF.",
                code="VALIDATION_ERROR",
                errors={"file": ["This field is required."]},
            )
        if upload.size > settings.REPORT_MAX_BYTES:
            raise BusinessRuleViolation(
                "Report PDFs must be 10 MB or smaller.", code="FILE_TOO_LARGE"
            )
        filename = os.path.basename(upload.name or "report.pdf")
        if not filename.lower().endswith(".pdf") or upload.content_type not in {
            "application/pdf",
            "application/octet-stream",
        }:
            raise APIError(
                "Only PDF files are accepted.",
                code="VALIDATION_ERROR",
                errors={"file": ["Upload a .pdf file."]},
            )

        with transaction.atomic():
            booking.report_file.save(filename, upload, save=True)
            if booking.status != ConsultationBooking.Status.COMPLETED:
                booking = transition_booking(
                    booking, ConsultationBooking.Status.COMPLETED, request.user
                )

        audit_record(
            actor=request.user,
            action="booking.report_upload",
            entity_type="consultation_booking",
            entity_id=str(booking.id),
            after={"filename": filename, "bytes": upload.size},
            request=request,
        )
        notify(
            booking.customer,
            type="booking.report_ready",
            title="Your consultation report is ready",
            body=(
                f"The report for {booking.booking_number} is ready to download "
                "from your booking page."
            ),
            data={
                "booking_id": str(booking.id),
                "download_url": report_download_path(booking),
            },
        )
        return Response(
            {
                "success": True,
                "message": "Report uploaded and the booking is marked complete.",
                "data": self._detail(booking, request),
            }
        )

    def _download_report(self, request, pk):
        token = request.query_params.get("token")
        if token:
            booking = ConsultationBooking.objects.filter(pk=pk).first()
            if booking is None or not verify_report_token(token, booking.id):
                raise PermissionDenied(
                    "This report link is invalid or has expired."
                )
        else:
            booking = self.get_object()
            user = request.user
            is_owner = booking.customer_id == user.id
            is_assigned = booking.astrologer.user_id == user.id
            is_admin = user.role == User.Role.SUPER_ADMIN
            if not (is_owner or is_assigned or is_admin):
                raise NotFound("Booking not found.")

        if not booking.report_file:
            raise NotFound("No report has been uploaded for this booking yet.")
        try:
            handle = booking.report_file.open("rb")
        except FileNotFoundError:
            raise NotFound("The report file is no longer available.")
        response = FileResponse(
            handle,
            as_attachment=True,
            filename=f"{booking.booking_number}-report.pdf",
            content_type="application/pdf",
        )
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        booking = self.get_object()
        self._ensure_assigned(booking, request)
        new_status = request.data.get("status")
        allowed = {choice[0] for choice in ConsultationBooking.Status.choices}
        if new_status not in allowed:
            raise APIError(
                "Unknown booking status.",
                code="VALIDATION_ERROR",
                errors={"status": ["Choose a valid status."]},
            )
        booking = transition_booking(booking, new_status, request.user)
        return Response(
            {
                "success": True,
                "message": "Booking status updated.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["post"], url_path="meeting-link")
    def meeting_link(self, request, pk=None):
        booking = self.get_object()
        self._ensure_assigned(booking, request)
        link = (request.data.get("meeting_link") or "").strip()
        if not link.startswith(("https://", "http://")):
            raise APIError(
                "Provide a valid meeting link.",
                code="VALIDATION_ERROR",
                errors={"meeting_link": ["Must be an http(s) URL."]},
            )
        booking.meeting_link = link
        booking.save(update_fields=["meeting_link", "updated_at"])
        return Response(
            {
                "success": True,
                "message": "Meeting link saved.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["get"])
    def kundali(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        is_owner = booking.customer_id == user.id
        is_assigned = booking.astrologer.user_id == user.id
        is_admin = user.role == User.Role.SUPER_ADMIN

        if not (is_owner or is_assigned or is_admin):
            raise NotFound("Booking not found.")

        kundali = KundaliDetail.objects.filter(booking=booking).first()
        if kundali is None:
            raise NotFound("Kundali details not found.")

        if is_admin and not (is_owner or is_assigned):
            audit_record(
                actor=user,
                action="booking.kundali_access",
                entity_type="consultation_booking",
                entity_id=str(booking.id),
                request=request,
            )

        response = Response(
            {
                "success": True,
                "message": "OK",
                "data": KundaliSerializer(kundali).data,
            }
        )
        response["Cache-Control"] = "no-store, private"
        return response


class ExpireHoldsView(APIView):
    """Admin trigger for the scheduled hold-expiry job (ops convenience)."""

    permission_classes = [IsSuperAdmin]

    def post(self, request):
        from .services import expire_pending_holds

        count = expire_pending_holds()
        return Response(
            {
                "success": True,
                "message": "Expired holds released.",
                "data": {"cancelled": count},
            }
        )
