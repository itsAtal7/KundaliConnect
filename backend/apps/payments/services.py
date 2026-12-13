"""Fee resolution, payment intents and idempotent fulfilment (BR-073..BR-077)."""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, BusinessRuleViolation
from apps.common.sequences import next_number

from . import gateway
from .exceptions import PaymentFailed, PaymentGatewayError, PaymentNotConfigured
from .models import CommissionRule, Payment, PaymentWebhookEvent

MONEY = Decimal("0.01")


def quantize(value) -> Decimal:
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def resolve_platform_fee(price, astrologer=None, category=None) -> tuple[Decimal, dict]:
    """Return (fee, rule snapshot) using astrologer → category → global (BR-077)."""
    today = timezone.localdate()
    rules = CommissionRule.objects.filter(
        effective_from__lte=today,
    ).filter(
        models_q_effective_to(today)
    )

    rule = None
    if astrologer is not None:
        rule = rules.filter(
            scope=CommissionRule.Scope.ASTROLOGER, scope_id=astrologer.id
        ).first()
    if rule is None and category is not None:
        rule = rules.filter(
            scope=CommissionRule.Scope.CATEGORY, scope_id=category.id
        ).first()
    if rule is None:
        rule = rules.filter(
            scope=CommissionRule.Scope.GLOBAL, scope_id__isnull=True
        ).first()

    if rule is None:
        percent = Decimal(str(settings.DEFAULT_PLATFORM_FEE_PERCENT))
        fee = quantize(Decimal(price) * percent / Decimal("100"))
        return fee, {
            "scope": "GLOBAL",
            "fee_type": "PERCENT",
            "value": str(percent),
            "source": "default",
        }

    if rule.fee_type == CommissionRule.FeeType.PERCENT:
        fee = quantize(Decimal(price) * rule.value / Decimal("100"))
    else:
        fee = quantize(rule.value)
    return fee, {
        "scope": rule.scope,
        "fee_type": rule.fee_type,
        "value": str(rule.value),
        "rule_id": str(rule.id),
    }


def models_q_effective_to(today):
    from django.db.models import Q

    return Q(effective_to__isnull=True) | Q(effective_to__gte=today)


def create_intent_for_booking(booking) -> dict:
    """Create a Payment row and, when configured, a Razorpay order for a booking."""
    payment = Payment.objects.create(
        payment_number=next_number("payment", "PAY"),
        user=booking.customer,
        purpose=Payment.Purpose.CONSULTATION,
        consultation_booking=booking,
        amount=booking.total_amount,
        currency=booking.currency,
        gateway=Payment.Gateway.RAZORPAY,
        status=Payment.Status.CREATED,
    )
    return _issue_intent(
        payment,
        receipt=booking.booking_number,
        notes={"booking_id": str(booking.id), "payment_id": str(payment.id)},
    )


def create_intent_for_pooja(booking) -> dict:
    """Create a Payment row and, when configured, a Razorpay order for a pooja booking."""
    payment = Payment.objects.create(
        payment_number=next_number("payment", "PAY"),
        user=booking.customer,
        purpose=Payment.Purpose.POOJA,
        pooja_booking=booking,
        amount=booking.total_amount,
        currency=booking.currency,
        gateway=Payment.Gateway.RAZORPAY,
        status=Payment.Status.CREATED,
    )
    return _issue_intent(
        payment,
        receipt=booking.booking_number,
        notes={"pooja_booking_id": str(booking.id), "payment_id": str(payment.id)},
    )


def create_intent_for_order(order, idempotency_key: str | None = None) -> dict:
    """Create a Payment row and, when configured, a Razorpay order for a shop order."""
    payment = Payment.objects.create(
        payment_number=next_number("payment", "PAY"),
        user=order.customer,
        purpose=Payment.Purpose.ORDER,
        order=order,
        amount=order.grand_total,
        currency=order.currency,
        gateway=Payment.Gateway.RAZORPAY,
        status=Payment.Status.CREATED,
        idempotency_key=idempotency_key or None,
    )
    return _issue_intent(
        payment,
        receipt=order.order_number,
        notes={"order_id": str(order.id), "payment_id": str(payment.id)},
    )


def _issue_intent(payment, *, receipt: str, notes: dict) -> dict:
    """Return the SPA payment contract, creating a gateway order when configured."""
    intent = {
        "id": str(payment.id),
        "payment_number": payment.payment_number,
        "status": payment.status,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "configured": False,
        "key_id": "",
        "gateway_order_id": None,
        "message": "",
    }

    if not gateway.is_configured():
        payment.failure_code = "PAYMENT_NOT_CONFIGURED"
        payment.failure_reason = (
            "Razorpay keys are not configured, so online payment cannot start. "
            "Your slot is held for a short while; please contact support."
        )
        payment.save(update_fields=["failure_code", "failure_reason", "updated_at"])
        intent["message"] = payment.failure_reason
        return intent

    try:
        order = gateway.create_order(
            int((payment.amount * 100).to_integral_value()),
            receipt=receipt,
            notes=notes,
        )
    except gateway.GatewayError as exc:
        payment.status = Payment.Status.FAILED
        payment.failure_code = "GATEWAY_ERROR"
        payment.failure_reason = str(exc)[:500]
        payment.save(
            update_fields=[
                "status",
                "failure_code",
                "failure_reason",
                "updated_at",
            ]
        )
        intent.update(status=payment.status, message="The payment gateway is unavailable.")
        return intent

    payment.gateway_order_id = order.get("id")
    payment.status = Payment.Status.PENDING
    payment.raw_response = {
        "order": {
            "id": order.get("id"),
            "amount": order.get("amount"),
            "currency": order.get("currency"),
            "status": order.get("status"),
        }
    }
    payment.save(
        update_fields=["gateway_order_id", "status", "raw_response", "updated_at"]
    )
    intent.update(
        status=payment.status,
        configured=True,
        key_id=settings.RAZORPAY_KEY_ID,
        gateway_order_id=payment.gateway_order_id,
        currency=order.get("currency", "INR"),
        message="Complete the payment to confirm your booking.",
    )
    return intent


def fulfil_payment(
    payment: Payment,
    *,
    gateway_payment_id: str,
    method: str = "",
    raw_response: dict | None = None,
    signature: str = "",
) -> Payment:
    """Mark a payment PAID and confirm its payable exactly once."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == Payment.Status.PAID:
            return payment
        if payment.status not in {Payment.Status.CREATED, Payment.Status.PENDING}:
            raise BusinessRuleViolation(
                "This payment can no longer be completed.",
                code="PAYMENT_ALREADY_COMPLETED",
            )

        booking = payment.consultation_booking
        pooja_booking = payment.pooja_booking
        order = payment.order
        if booking is None and pooja_booking is None and order is None:
            raise APIError("This payment is not linked to a payable.", code="VALIDATION_ERROR")

        if booking is not None:
            if booking.status not in {
                "PENDING_PAYMENT",
                "CONFIRMED",
            }:
                raise BusinessRuleViolation(
                    "This booking is no longer awaiting payment.",
                    code="PAYMENT_ALREADY_COMPLETED",
                )
            if booking.status == "PENDING_PAYMENT":
                from apps.consultations.services import confirm_booking

                confirm_booking(booking)
        elif pooja_booking is not None:
            if pooja_booking.status not in {
                "PENDING_PAYMENT",
                "CONFIRMED",
            }:
                raise BusinessRuleViolation(
                    "This pooja booking is no longer awaiting payment.",
                    code="PAYMENT_ALREADY_COMPLETED",
                )
            if pooja_booking.status == "PENDING_PAYMENT":
                from apps.pooja.services import confirm_booking as confirm_pooja

                confirm_pooja(pooja_booking)
        else:
            if order.status not in {
                "PENDING_PAYMENT",
                "CONFIRMED",
            }:
                raise BusinessRuleViolation(
                    "This order is no longer awaiting payment.",
                    code="PAYMENT_ALREADY_COMPLETED",
                )
            if order.status == "PENDING_PAYMENT":
                from apps.orders.services import confirm_order

                confirm_order(order)

        payment.status = Payment.Status.PAID
        payment.gateway_payment_id = gateway_payment_id
        payment.method = method[:40]
        payment.verified_at = timezone.now()
        payment.failure_code = ""
        payment.failure_reason = ""
        if signature:
            payment.gateway_signature = signature
        if raw_response:
            payment.raw_response = _redact(raw_response)
        payment.save(
            update_fields=[
                "status",
                "gateway_payment_id",
                "method",
                "verified_at",
                "failure_code",
                "failure_reason",
                "gateway_signature",
                "raw_response",
                "updated_at",
            ]
        )

    audit_record(
        actor=None,
        action="payment.captured",
        entity_type="payment",
        entity_id=str(payment.id),
        after={
            "payment_number": payment.payment_number,
            "amount": str(payment.amount),
            "gateway_payment_id": payment.gateway_payment_id,
        },
    )
    return payment


def _redact(payload: dict) -> dict:
    """Never persist instrument data or signatures in the raw payload."""
    safe = {}
    for key in ("id", "order_id", "amount", "currency", "status", "method", "captured"):
        if key in payload:
            safe[key] = payload[key]
    return {"payment": safe}


def verify_payment(
    payment: Payment,
    *,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> Payment:
    if payment.status == Payment.Status.PAID:
        return payment
    if not gateway.is_configured():
        raise PaymentNotConfigured()

    if not payment.gateway_order_id or payment.gateway_order_id != razorpay_order_id:
        raise APIError(
            "This payment does not match the gateway order.",
            code="VALIDATION_ERROR",
            errors={"razorpay_order_id": ["Order mismatch."]},
        )

    if not gateway.verify_checkout_signature(
        razorpay_order_id, razorpay_payment_id, razorpay_signature
    ):
        raise APIError(
            "The payment signature could not be verified.",
            code="PAYMENT_SIGNATURE_INVALID",
        )

    try:
        entity = gateway.fetch_payment(razorpay_payment_id)
    except gateway.GatewayError as exc:
        raise PaymentGatewayError(str(exc)) from exc

    if entity.get("order_id") != razorpay_order_id:
        raise PaymentFailed("The gateway reported a different order.")
    if entity.get("status") not in {"captured", "authorized"}:
        raise PaymentFailed("The gateway has not captured this payment.")
    if int(entity.get("amount", 0)) != int(
        (payment.amount * 100).to_integral_value()
    ):
        raise PaymentFailed("The captured amount does not match the booking total.")

    return fulfil_payment(
        payment,
        gateway_payment_id=razorpay_payment_id,
        method=str(entity.get("method") or ""),
        raw_response=entity,
        signature=razorpay_signature,
    )


def process_webhook(raw_body: bytes, signature: str, event_id: str = "") -> PaymentWebhookEvent:
    """Verify, record and idempotently process a Razorpay webhook (BR-074)."""
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not secret:
        raise PaymentNotConfigured("Webhook verification is not configured.")
    if not gateway.verify_webhook_signature(raw_body, signature):
        raise APIError(
            "Invalid webhook signature.",
            code="PAYMENT_SIGNATURE_INVALID",
        )

    try:
        payload = json.loads(raw_body.decode())
    except (UnicodeDecodeError, ValueError) as exc:
        raise APIError("Malformed webhook payload.", code="VALIDATION_ERROR") from exc

    event_type = str(payload.get("event") or "")
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    identifier = (
        event_id
        or str(payload.get("event_id") or "")
        or f"{event_type}:{payload_hash[:32]}"
    )

    event, created = PaymentWebhookEvent.objects.get_or_create(
        event_id=identifier,
        defaults={
            "event_type": event_type,
            "payload_hash": payload_hash,
            "status": PaymentWebhookEvent.Status.RECEIVED,
        },
    )
    if not created:
        return event

    payment_entity = (
        payload.get("payload", {}).get("payment", {}).get("entity", {}) or {}
    )
    order_id = str(payment_entity.get("order_id") or "")

    try:
        payment = Payment.objects.filter(gateway_order_id=order_id).first()
        event.gateway_order_id = order_id

        if payment is None:
            event.status = PaymentWebhookEvent.Status.IGNORED
        elif event_type == "payment.captured":
            if int(payment_entity.get("amount", 0)) != int(
                (payment.amount * 100).to_integral_value()
            ):
                raise PaymentFailed("Webhook amount does not match the payment record.")
            fulfil_payment(
                payment,
                gateway_payment_id=str(payment_entity.get("id") or ""),
                method=str(payment_entity.get("method") or ""),
                raw_response=payment_entity,
            )
            event.status = PaymentWebhookEvent.Status.PROCESSED
        elif event_type == "payment.failed":
            if payment.status in {Payment.Status.CREATED, Payment.Status.PENDING}:
                payment.status = Payment.Status.FAILED
                payment.failure_code = str(
                    payment_entity.get("error_code") or "PAYMENT_FAILED"
                )[:60]
                payment.failure_reason = str(
                    payment_entity.get("error_description") or ""
                )[:500]
                payment.save(
                    update_fields=[
                        "status",
                        "failure_code",
                        "failure_reason",
                        "updated_at",
                    ]
                )
            event.status = PaymentWebhookEvent.Status.PROCESSED
        else:
            event.status = PaymentWebhookEvent.Status.IGNORED

        event.processed_at = timezone.now()
        event.save(
            update_fields=[
                "gateway_order_id",
                "status",
                "processed_at",
                "error",
            ]
        )
    except (APIError, BusinessRuleViolation) as exc:
        event.status = PaymentWebhookEvent.Status.FAILED
        event.error = str(exc)[:500]
        event.processed_at = timezone.now()
        event.save(update_fields=["status", "error", "processed_at"])
    return event
