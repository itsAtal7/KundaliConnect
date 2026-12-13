from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel


class CommissionRule(UUIDModel, TimeStampedModel):
    """Platform-fee rule; resolution is astrologer → category → global (BR-077)."""

    class Scope(models.TextChoices):
        GLOBAL = "GLOBAL", "Global"
        ASTROLOGER = "ASTROLOGER", "Astrologer"
        CATEGORY = "CATEGORY", "Category"

    class FeeType(models.TextChoices):
        PERCENT = "PERCENT", "Percent"
        FLAT = "FLAT", "Flat INR"

    scope = models.CharField(max_length=20, choices=Scope.choices, default=Scope.GLOBAL)
    scope_id = models.UUIDField(null=True, blank=True)
    fee_type = models.CharField(max_length=10, choices=FeeType.choices, default=FeeType.PERCENT)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-effective_from", "scope"]
        indexes = [models.Index(fields=["scope", "scope_id", "effective_from"])]
        constraints = [
            models.CheckConstraint(
                check=models.Q(value__gte=0), name="commission_rule_value_non_negative"
            ),
        ]

    def __str__(self):
        return f"{self.scope} {self.fee_type} {self.value}"


class Commission(UUIDModel, TimeStampedModel):
    """Fee + astrologer-payable ledger row created when payment is captured."""

    class Source(models.TextChoices):
        ORDER_ITEM = "ORDER_ITEM", "Order item"
        CONSULTATION = "CONSULTATION", "Consultation"
        POOJA = "POOJA", "Pooja"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PAYABLE = "PAYABLE", "Payable"
        PAID = "PAID", "Paid"
        VOID = "VOID", "Void"
        REVERSED = "REVERSED", "Reversed"

    astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="commissions",
    )
    source_type = models.CharField(max_length=20, choices=Source.choices)
    consultation_booking = models.OneToOneField(
        "consultations.ConsultationBooking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="commission",
    )
    pooja_booking = models.OneToOneField(
        "pooja.PoojaBooking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="commission",
    )
    order_item = models.OneToOneField(
        "orders.OrderItem",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="commission",
    )
    astrologer_price = models.DecimalField(max_digits=12, decimal_places=2)
    platform_fee = models.DecimalField(max_digits=12, decimal_places=2)
    total_charged = models.DecimalField(max_digits=12, decimal_places=2)
    fee_rule_snapshot = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    earned_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-earned_at"]
        indexes = [models.Index(fields=["astrologer", "status", "earned_at"])]


class Payment(BaseModel):
    class Purpose(models.TextChoices):
        ORDER = "ORDER", "Order"
        CONSULTATION = "CONSULTATION", "Consultation"
        POOJA = "POOJA", "Pooja"

    class Gateway(models.TextChoices):
        RAZORPAY = "RAZORPAY", "Razorpay"
        MANUAL = "MANUAL", "Manual"

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"
        PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED", "Partially refunded"
        REFUNDED = "REFUNDED", "Refunded"

    payment_number = models.CharField(max_length=24, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    consultation_booking = models.ForeignKey(
        "consultations.ConsultationBooking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    pooja_booking = models.ForeignKey(
        "pooja.PoojaBooking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    order = models.ForeignKey(
        "orders.Order",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    gateway = models.CharField(
        max_length=20, choices=Gateway.choices, default=Gateway.RAZORPAY
    )
    gateway_order_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    gateway_payment_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    gateway_signature = models.CharField(max_length=255, blank=True, default="")
    method = models.CharField(max_length=40, blank=True, default="")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CREATED, db_index=True
    )
    idempotency_key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    failure_code = models.CharField(max_length=60, blank=True, default="")
    failure_reason = models.TextField(blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gt=0), name="payment_amount_positive"
            ),
            models.UniqueConstraint(
                fields=["consultation_booking"],
                condition=models.Q(status="PAID"),
                name="one_paid_payment_per_booking",
            ),
            models.UniqueConstraint(
                fields=["pooja_booking"],
                condition=models.Q(status="PAID"),
                name="one_paid_payment_per_pooja_booking",
            ),
            models.UniqueConstraint(
                fields=["order"],
                condition=models.Q(status="PAID"),
                name="one_paid_payment_per_order",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["status", "purpose"]),
        ]

    def __str__(self):
        return self.payment_number


class Refund(UUIDModel, TimeStampedModel):
    """Full or partial refund against a captured payment (BR-067, FR-PAY-06)."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSED = "PROCESSED", "Processed"
        FAILED = "FAILED", "Failed"

    class Method(models.TextChoices):
        RAZORPAY = "RAZORPAY", "Razorpay"
        MANUAL = "MANUAL", "Manual (bank transfer)"

    refund_number = models.CharField(max_length=24, unique=True)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    order = models.ForeignKey(
        "orders.Order",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    pooja_booking = models.ForeignKey(
        "pooja.PoojaBooking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING
    )
    method = models.CharField(
        max_length=12, choices=Method.choices, default=Method.RAZORPAY
    )
    gateway_refund_id = models.CharField(max_length=100, blank=True, default="")
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True, default="")
    notes = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["payment", "status"]),
            models.Index(fields=["status", "-created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gt=0), name="refund_amount_positive"
            ),
        ]

    def __str__(self):
        return self.refund_number


class PaymentWebhookEvent(UUIDModel, TimeStampedModel):
    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Received"
        PROCESSED = "PROCESSED", "Processed"
        IGNORED = "IGNORED", "Ignored"
        FAILED = "FAILED", "Failed"

    event_id = models.CharField(max_length=120, unique=True)
    event_type = models.CharField(max_length=80, blank=True, default="")
    gateway_order_id = models.CharField(max_length=100, blank=True, default="")
    payload_hash = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEIVED)
    processed_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event_type}:{self.event_id}"


# Kept close to the ledger so callers do not import Decimal ad hoc.
ZERO = Decimal("0.00")
