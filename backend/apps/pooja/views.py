import mimetypes
import os

from django.conf import settings
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.audit.services import record as audit_record
from apps.common.exceptions import (
    APIError,
    BusinessRuleViolation,
    NotFound,
    PermissionDenied,
)
from apps.common.permissions import IsAstrologerOrAdmin, IsVerifiedCustomer

from .models import PoojaBooking, PoojaCategory, PoojaService
from .proofs import verify_proof_token
from .serializers import (
    PoojaAssignSerializer,
    PoojaBookingCreateSerializer,
    PoojaBookingDetailSerializer,
    PoojaBookingListSerializer,
    PoojaCategorySerializer,
    PoojaServiceSerializer,
    PoojaServiceWriteSerializer,
    PoojaStatusSerializer,
    PoojaUpdateCreateSerializer,
)
from .services import (
    assign_practitioner,
    cancel_booking,
    create_booking,
    publish_update,
    transition_booking,
)

ALLOWED_PROOF_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "video/mp4",
    "application/pdf",
}


def _is_staff(user) -> bool:
    return bool(
        getattr(user, "is_authenticated", False)
        and user.role in {User.Role.SUPER_ADMIN, User.Role.ASTROLOGER}
    )


class PoojaCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = PoojaCategorySerializer
    queryset = PoojaCategory.objects.filter(is_active=True)
    pagination_class = None
    lookup_field = "slug"


class PoojaServiceViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAstrologerOrAdmin()]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return PoojaServiceWriteSerializer
        return PoojaServiceSerializer

    def get_queryset(self):
        base = PoojaService.objects.select_related("category")
        is_staff_write = self.request.method not in ("GET", "HEAD", "OPTIONS")
        if is_staff_write and _is_staff(self.request.user):
            queryset = base.filter(deleted_at__isnull=True)
        else:
            queryset = base.filter(is_active=True, deleted_at__isnull=True)

        params = self.request.query_params
        manage = params.get("manage")
        if manage in {"true", "True", "1"} and _is_staff(self.request.user):
            queryset = base.filter(deleted_at__isnull=True)

        mine = params.get("mine")
        if mine in {"true", "True", "1"} and _is_staff(self.request.user):
            queryset = base.filter(deleted_at__isnull=True)
            if self.request.user.role == User.Role.ASTROLOGER:
                queryset = queryset.filter(owner=self.request.user)
        category = params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)
        special = params.get("is_ujjain_special")
        if special in {"true", "True", "1"}:
            queryset = queryset.filter(is_ujjain_special=True)
        search = params.get("q")
        if search:
            queryset = queryset.filter(name__icontains=search)
        ordering = params.get("ordering")
        if ordering in {"price", "-price", "name", "-name", "sort_order"}:
            queryset = queryset.order_by(ordering)
        return queryset

    def perform_create(self, serializer):
        service = serializer.save(
            owner=self.request.user,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        audit_record(
            actor=self.request.user,
            action="pooja_service.create",
            entity_type="pooja_service",
            entity_id=str(service.id),
            after={"name": service.name, "price": str(service.price)},
            request=self.request,
        )

    def perform_update(self, serializer):
        service = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="pooja_service.update",
            entity_type="pooja_service",
            entity_id=str(service.id),
            after={"name": service.name, "price": str(service.price)},
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        service = self.get_object()
        service.deleted_at = timezone.now()
        service.is_active = False
        service.save(update_fields=["deleted_at", "is_active", "updated_at"])
        audit_record(
            actor=request.user,
            action="pooja_service.delete",
            entity_type="pooja_service",
            entity_id=str(service.id),
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class PoojaBookingViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]
    lookup_field = "pk"

    def get_permissions(self):
        if self.action == "create":
            return [IsVerifiedCustomer()]
        if self.action == "proof" and self.request.query_params.get("token"):
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "list":
            return PoojaBookingListSerializer
        if self.action == "create":
            return PoojaBookingCreateSerializer
        return PoojaBookingDetailSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = PoojaBooking.objects.select_related(
            "customer", "service", "assigned_astrologer"
        )
        if not _is_staff(user):
            queryset = queryset.filter(customer=user)

        params = self.request.query_params
        status_filter = params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        service = params.get("service")
        if service:
            queryset = queryset.filter(service__slug=service)
        return queryset

    def _detail(self, booking, request):
        return PoojaBookingDetailSerializer(
            booking, context={"request": request}
        ).data

    def _ensure_staff(self):
        if not _is_staff(self.request.user):
            raise PermissionDenied(
                "Only the platform team may update pooja bookings."
            )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, payment_intent = create_booking(
            request.user, serializer.validated_data
        )
        data = self._detail(booking, request)
        data["payment"] = payment_intent
        return Response(
            {
                "success": True,
                "message": "Pooja booking created. Complete payment to confirm it.",
                "data": data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if not _is_staff(request.user) and booking.customer_id != request.user.id:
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
                "message": "Pooja booking cancelled.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        self._ensure_staff()
        booking = self.get_object()
        serializer = PoojaStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        allowed = {choice[0] for choice in PoojaBooking.Status.choices}
        if new_status not in allowed:
            raise APIError(
                "Unknown pooja booking status.",
                code="VALIDATION_ERROR",
                errors={"status": ["Choose a valid status."]},
            )
        booking = transition_booking(
            booking,
            new_status,
            request.user,
            note=serializer.validated_data.get("note", ""),
            confirmed_date=serializer.validated_data.get("confirmed_date"),
            venue=serializer.validated_data.get("venue", ""),
        )
        return Response(
            {
                "success": True,
                "message": "Pooja booking status updated.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        self._ensure_staff()
        booking = self.get_object()
        serializer = PoojaAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        astrologer = AstrologerProfile.objects.filter(
            pk=serializer.validated_data["astrologer_id"]
        ).first()
        if astrologer is None or not astrologer.user.is_active:
            raise NotFound("Astrologer not found.")
        booking = assign_practitioner(booking, astrologer)
        return Response(
            {
                "success": True,
                "message": "Practitioner assigned.",
                "data": self._detail(booking, request),
            }
        )

    @action(detail=True, methods=["post"])
    def updates(self, request, pk=None):
        self._ensure_staff()
        booking = self.get_object()
        serializer = PoojaUpdateCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        proof = request.FILES.get("proof")
        if proof is not None:
            if proof.size > settings.POOJA_PROOF_MAX_BYTES:
                raise BusinessRuleViolation(
                    "Proof files must be 25 MB or smaller.", code="FILE_TOO_LARGE"
                )
            content_type = (proof.content_type or "").lower()
            extension = os.path.splitext(proof.name or "")[1].lower()
            if content_type not in ALLOWED_PROOF_CONTENT_TYPES or extension not in {
                ".jpg",
                ".jpeg",
                ".png",
                ".webp",
                ".mp4",
                ".pdf",
            }:
                raise APIError(
                    "Upload a JPG, PNG, WebP, MP4 or PDF file.",
                    code="VALIDATION_ERROR",
                    errors={"proof": ["Unsupported file type."]},
                )

        desired_status = request.data.get("status")
        if desired_status:
            booking = transition_booking(
                booking,
                desired_status,
                request.user,
                note=request.data.get("status_note", ""),
                confirmed_date=request.data.get("confirmed_date") or None,
            )

        update = publish_update(
            booking,
            actor=request.user,
            title=serializer.validated_data["title"],
            note=serializer.validated_data.get("note", ""),
            proof=proof,
        )
        return Response(
            {
                "success": True,
                "message": "Update published to the customer.",
                "data": {
                    "update_id": str(update.id),
                    "booking": self._detail(booking, request),
                },
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["get"],
        url_path=r"updates/(?P<update_id>[^/.]+)/proof",
    )
    def proof(self, request, pk=None, update_id=None):
        token = request.query_params.get("token")
        booking = PoojaBooking.objects.filter(pk=pk).first()
        if booking is None:
            raise NotFound("Booking not found.")
        update = booking.updates.filter(pk=update_id).first()
        if update is None or not update.proof_file:
            raise NotFound("No proof has been published for this update.")

        if token:
            if not verify_proof_token(token, booking.id, update.id):
                raise PermissionDenied("This proof link is invalid or has expired.")
        else:
            user = request.user
            if not (
                _is_staff(user) or booking.customer_id == getattr(user, "id", None)
            ):
                raise NotFound("Booking not found.")

        try:
            handle = update.proof_file.open("rb")
        except FileNotFoundError:
            raise NotFound("The proof file is no longer available.")
        filename = update.proof_original_name or os.path.basename(update.proof_file.name)
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        response = FileResponse(
            handle, as_attachment=True, filename=filename, content_type=content_type
        )
        response["Cache-Control"] = "private, no-store"
        return response
