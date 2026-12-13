"""Refunds and reconciliation (FR-PAY-06..08, BR-067).

A refund is always recorded against a captured payment. The gateway call happens
first; only a processed refund moves the payment, order and commission ledger.
When Razorpay keys are absent an operator may record a manual (bank transfer)
refund, which is labelled MANUAL in the ledger.
"""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, BusinessRuleViolation
from apps.common.sequences import next_number

from . import gateway
from .exceptions import PaymentGatewayError, PaymentNotConfigured
from .models import Payment, Refund

MONEY = Decimal("0.01")
ZERO = Decimal("0.00")


def quantize(value) -> Decimal:
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def refunded_total(payment) -> Decimal:
    value = payment.refunds.filter(status=Refund.Status.PROCESSED).aggregate(
        total=Sum("amount")
    )["total"]
    return quantize(value or ZERO)


def refundable_amount(payment) -> Decimal:
    return quantize(Decimal(payment.amount) - refunded_total(payment))


def create_refund(
    payment: Payment,
    *,
    amount=None,
    reason: str = "",
    actor=None,
    manual: bool = False,
) -> Refund:
    from apps.orders.models import Order, OrderStatusHistory
    from apps.payments.models import Commission

    if payment.order is None and payment.pooja_booking is None:
        raise BusinessRuleViolation(
            "Only shop orders and pooja bookings can be refunded here.",
            code="REFUND_NOT_SUPPORTED",
        )

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status not in {
            Payment.Status.PAID,
            Payment.Status.PARTIALLY_REFUNDED,
        }:
            raise BusinessRuleViolation(
                "Only a captured payment can be refunded.",
                code="PAYMENT_NOT_REFUNDABLE",
            )

        remaining = refundable_amount(payment)
        if remaining <= ZERO:
            raise BusinessRuleViolation(
                "This payment is already fully refunded.",
                code="PAYMENT_ALREADY_REFUNDED",
            )
        requested = remaining if amount is None else quantize(amount)
        if requested <= ZERO or requested > remaining:
            raise APIError(
                "Enter a refund amount up to the refundable balance.",
                code="VALIDATION_ERROR",
                errors={"amount": [f"Maximum refundable is {remaining}."]},
            )

        method = Refund.Method.MANUAL
        gateway_refund_id = ""
        status = Refund.Status.PROCESSED
        raw = {}
        if not manual:
            if not gateway.is_configured() or not payment.gateway_payment_id:
                raise PaymentNotConfigured(
                    "Razorpay is not configured, so an online refund cannot be "
                    "sent. Record a manual refund instead."
                )
            method = Refund.Method.RAZORPAY
            try:
                entity = gateway.create_refund(
                    payment.gateway_payment_id,
                    int((requested * 100).to_integral_value()),
                    notes={"reason": reason[:200], "payment": payment.payment_number},
                )
            except gateway.GatewayError as exc:
                raise PaymentGatewayError(str(exc)) from exc
            gateway_refund_id = str(entity.get("id") or "")
            status = {
                "processed": Refund.Status.PROCESSED,
                "pending": Refund.Status.PENDING,
                "failed": Refund.Status.FAILED,
            }.get(str(entity.get("status") or "").lower(), Refund.Status.PROCESSED)
            if status == Refund.Status.FAILED:
                raise PaymentGatewayError("The gateway rejected this refund.")
            raw = {
                "refund": {
                    key: entity.get(key)
                    for key in ("id", "amount", "currency", "status", "speed_processed")
                }
            }

        refund = Refund.objects.create(
            refund_number=next_number("refund", "REF"),
            payment=payment,
            order=payment.order,
            pooja_booking=payment.pooja_booking,
            amount=requested,
            currency=payment.currency,
            reason=reason,
            status=status,
            method=method,
            gateway_refund_id=gateway_refund_id,
            initiated_by=actor if getattr(actor, "is_authenticated", False) else None,
            processed_at=timezone.now() if status == Refund.Status.PROCESSED else None,
            notes=raw,
        )

        if status != Refund.Status.PROCESSED:
            return refund

        total = quantize(refunded_total(payment) + requested)
        payment.status = (
            Payment.Status.REFUNDED
            if total >= Decimal(payment.amount)
            else Payment.Status.PARTIALLY_REFUNDED
        )
        payment.save(update_fields=["status", "updated_at"])
        full = total >= Decimal(payment.amount)

        if payment.order is not None:
            order = payment.order
            order.payment_status = (
                Order.PaymentStatus.REFUNDED
                if full
                else Order.PaymentStatus.PARTIALLY_REFUNDED
            )
            fields = ["payment_status", "updated_at"]
            previous = order.status
            if full and order.status not in {
                Order.Status.CANCELLED,
                Order.Status.REFUNDED,
            }:
                order.status = Order.Status.REFUNDED
                fields.append("status")
            order.save(update_fields=fields)
            if previous != order.status:
                OrderStatusHistory.objects.create(
                    order=order,
                    from_status=previous,
                    to_status=order.status,
                    note="Refund completed by the platform team.",
                )
            if full:
                Commission.objects.filter(order_item__order=order).update(
                    status=Commission.Status.REVERSED
                )

        if payment.pooja_booking is not None and full:
            booking = payment.pooja_booking
            booking.status = "REFUNDED"
            booking.save(update_fields=["status", "updated_at"])
            Commission.objects.filter(pooja_booking=booking).update(
                status=Commission.Status.REVERSED
            )

    audit_record(
        actor=actor,
        action="payment.refund",
        entity_type="payment",
        entity_id=str(payment.id),
        after={
            "refund_number": refund.refund_number,
            "amount": str(refund.amount),
            "method": refund.method,
            "status": refund.status,
        },
    )

    customer = payment.order.customer if payment.order_id else (
        payment.pooja_booking.customer if payment.pooja_booking_id else None
    )
    if customer is not None:
        from apps.notifications.services import notify

        notify(
            customer,
            type="payment.refunded",
            title="Refund processed",
            body=(
                f"Rs. {refund.amount} has been refunded against "
                f"{payment.payment_number}. Bank timelines depend on your provider."
            ),
            data={"refund_number": refund.refund_number, "payment_id": str(payment.id)},
        )
    return refund


def reconciliation_report() -> dict:
    """Money in / money out plus the mismatches an operator must chase."""
    payments = Payment.objects.all()
    by_status = {
        row["status"]: {"count": row["count"], "amount": str(row["amount"] or ZERO)}
        for row in payments.values("status").annotate(
            count=Count("id"), amount=Sum("amount")
        )
    }
    captured = payments.filter(
        status__in=[
            Payment.Status.PAID,
            Payment.Status.PARTIALLY_REFUNDED,
            Payment.Status.REFUNDED,
        ]
    ).aggregate(total=Sum("amount"))["total"] or ZERO
    refunds = Refund.objects.all()
    refund_status = {
        row["status"]: {"count": row["count"], "amount": str(row["amount"] or ZERO)}
        for row in refunds.values("status").annotate(
            count=Count("id"), amount=Sum("amount")
        )
    }
    refunded = refunds.filter(status=Refund.Status.PROCESSED).aggregate(
        total=Sum("amount")
    )["total"] or ZERO

    paid_order_not_confirmed = list(
        payments.filter(
            purpose=Payment.Purpose.ORDER,
            status=Payment.Status.PAID,
            order__isnull=False,
        )
        .exclude(order__status__in=["CONFIRMED", "PROCESSING", "PACKED", "SHIPPED",
                                    "DELIVERED", "RETURN_REQUESTED", "RETURNED",
                                    "REFUNDED"])
        .values("payment_number", "order__order_number")
    )
    captured_without_gateway_id = list(
        payments.filter(status=Payment.Status.PAID)
        .filter(Q(gateway_payment_id__isnull=True) | Q(gateway_payment_id=""))
        .values("payment_number", "purpose")
    )
    from apps.orders.models import Order

    order_without_paid_payment = list(
        Order.objects.filter(
            status__in=[Order.Status.CONFIRMED, Order.Status.SHIPPED],
            payment_status=Order.PaymentStatus.PAID,
        )
        .exclude(payments__status=Payment.Status.PAID)
        .values("order_number")
    )

    over_refunded = []
    for payment in payments.filter(status__in=[
        Payment.Status.PAID,
        Payment.Status.PARTIALLY_REFUNDED,
        Payment.Status.REFUNDED,
    ]).prefetch_related("refunds"):
        total = refunded_total(payment)
        if total > Decimal(payment.amount):
            over_refunded.append(
                {
                    "payment_number": payment.payment_number,
                    "amount": str(payment.amount),
                    "refunded": str(total),
                }
            )

    issues = {
        "paid_order_not_confirmed": {
            "count": len(paid_order_not_confirmed),
            "items": paid_order_not_confirmed[:50],
        },
        "captured_without_gateway_id": {
            "count": len(captured_without_gateway_id),
            "items": captured_without_gateway_id[:50],
        },
        "paid_order_without_paid_payment": {
            "count": len(order_without_paid_payment),
            "items": order_without_paid_payment[:50],
        },
        "over_refunded_payments": {
            "count": len(over_refunded),
            "items": over_refunded[:50],
        },
    }

    return {
        "generated_at": timezone.now(),
        "currency": "INR",
        "payments": {
            "total": payments.count(),
            "captured_total": str(quantize(captured)),
            "refunded_total": str(quantize(refunded)),
            "net_total": str(quantize(Decimal(captured) - Decimal(refunded))),
            "by_status": by_status,
        },
        "refunds": {
            "count": refunds.count(),
            "by_status": refund_status,
        },
        "issues": issues,
        "gateway_configured": gateway.is_configured(),
    }
