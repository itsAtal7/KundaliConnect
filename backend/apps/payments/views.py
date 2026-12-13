from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.common.exceptions import NotFound
from apps.common.permissions import IsSuperAdmin

from .models import Payment, Refund
from .refunds import create_refund, reconciliation_report
from .serializers import (
    PaymentSerializer,
    PaymentVerifySerializer,
    RefundCreateSerializer,
    RefundSerializer,
)
from .services import (
    create_intent_for_booking,
    create_intent_for_order,
    create_intent_for_pooja,
    process_webhook,
    verify_payment,
)


def _scoped_payments(user):
    if user.role == User.Role.SUPER_ADMIN:
        return Payment.objects.all()
    if user.role == User.Role.ASTROLOGER:
        # Shared, status-only visibility (PERMISSIONS §3); serializer omits instruments.
        return Payment.objects.filter(purpose=Payment.Purpose.CONSULTATION)
    return Payment.objects.filter(user=user)


class PaymentListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        queryset = _scoped_payments(self.request.user).select_related("user")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        purpose = self.request.query_params.get("purpose")
        if purpose:
            queryset = queryset.filter(purpose=purpose)
        return queryset


class PaymentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentSerializer
    lookup_field = "pk"

    def get_queryset(self):
        return _scoped_payments(self.request.user)


class VerifyPaymentView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk)
        is_admin = IsSuperAdmin().has_permission(request, self)
        if payment.user_id is not None and payment.user_id != getattr(
            request.user, "id", None
        ) and not is_admin:
            return Response(
                {
                    "success": False,
                    "message": "Payment not found.",
                    "code": "NOT_FOUND",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PaymentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = verify_payment(payment, **serializer.validated_data)
        return Response(
            {
                "success": True,
                "message": "Payment verified and confirmed.",
                "data": PaymentSerializer(payment).data,
            }
        )


class RetryPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk, user=request.user)
        booking = payment.consultation_booking
        pooja_booking = payment.pooja_booking
        order = payment.order
        if booking is None and pooja_booking is None and order is None:
            return Response(
                {
                    "success": False,
                    "message": "This payment has no retryable booking.",
                    "code": "VALIDATION_ERROR",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if payment.status == Payment.Status.PAID:
            return Response(
                {
                    "success": False,
                    "message": "This payment is already complete.",
                    "code": "PAYMENT_ALREADY_COMPLETED",
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        payable = booking if booking is not None else (pooja_booking or order)
        if payable.status != "PENDING_PAYMENT":
            return Response(
                {
                    "success": False,
                    "message": "This booking is no longer awaiting payment.",
                    "code": "PAYMENT_ALREADY_COMPLETED",
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if payment.status == Payment.Status.PENDING:
            payment.status = Payment.Status.CANCELLED
            payment.save(update_fields=["status", "updated_at"])
        if booking is not None:
            intent = create_intent_for_booking(booking)
        elif pooja_booking is not None:
            intent = create_intent_for_pooja(pooja_booking)
        else:
            intent = create_intent_for_order(order)
        return Response(
            {
                "success": True,
                "message": "New payment instruction created.",
                "data": intent,
            },
            status=status.HTTP_201_CREATED,
        )


class RazorpayWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature", "")
        event_id = request.headers.get("X-Razorpay-Event-Id", "")
        event = process_webhook(request.body, signature, event_id=event_id)
        return Response(
            {
                "success": event.status == "PROCESSED",
                "message": event.status,
                "data": {"event_id": event.event_id, "status": event.status},
            }
        )


class AdminRefundViewSet(viewsets.ReadOnlyModelViewSet):
    """Refund ledger for the platform team (FR-PAY-06)."""

    permission_classes = [IsSuperAdmin]
    serializer_class = RefundSerializer
    queryset = Refund.objects.select_related("payment")

    def get_queryset(self):
        queryset = self.queryset
        params = self.request.query_params
        refund_status = params.get("status")
        if refund_status:
            queryset = queryset.filter(status=refund_status)
        payment_id = params.get("payment")
        if payment_id:
            queryset = queryset.filter(payment_id=payment_id)
        return queryset

    def create(self, request):
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = Payment.objects.filter(pk=serializer.validated_data["payment_id"]).first()
        if payment is None:
            raise NotFound("Payment not found.")
        refund = create_refund(
            payment,
            amount=serializer.validated_data.get("amount"),
            reason=serializer.validated_data["reason"],
            actor=request.user,
            manual=serializer.validated_data.get("manual", False),
        )
        return Response(
            {
                "success": True,
                "message": "Refund recorded.",
                "data": RefundSerializer(refund).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"], url_path="reconciliation")
    def reconciliation(self, request):
        return Response(
            {"success": True, "message": "OK", "data": reconciliation_report()}
        )
