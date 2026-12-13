from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel

from .proofs import private_proof_storage

DEFAULT_DISCLAIMER = (
    "Pooja and Anushthan are traditional spiritual practices. They are not medical "
    "treatment and do not guarantee any outcome."
)


class PoojaCategory(UUIDModel, TimeStampedModel):
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True)
    description = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "pooja categories"

    def __str__(self):
        return self.name


class PoojaService(BaseModel):
    """Bookable pooja/anushthan offering, shared between admin and astrologers."""

    category = models.ForeignKey(
        PoojaCategory, on_delete=models.PROTECT, related_name="services"
    )
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=190, unique=True)
    what_it_is = models.TextField(blank=True)
    traditional_significance = models.TextField(blank=True)
    suitable_for = models.TextField(blank=True)
    inclusions = models.JSONField(default=list, blank=True)
    performed_at = models.CharField(max_length=200, blank=True)
    duration_text = models.CharField(max_length=100, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    discount_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    what_customer_receives = models.TextField(blank=True)
    proof_policy = models.TextField(blank=True)
    image_url = models.URLField(max_length=500, blank=True)
    gallery = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    is_ujjain_special = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    disclaimer = models.TextField(default=DEFAULT_DISCLAIMER)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Recorded for reporting only; never restricts editing (OD-01).",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["sort_order", "price", "name"]
        indexes = [
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["is_ujjain_special"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(price__gt=0), name="pooja_service_price_positive"
            ),
            models.CheckConstraint(
                check=models.Q(discount_price__isnull=True)
                | (models.Q(discount_price__gte=0) & models.Q(discount_price__lte=models.F("price"))),
                name="pooja_service_discount_within_price",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def effective_price(self):
        return self.discount_price if self.discount_price is not None else self.price

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "pooja"
            candidate = base
            suffix = 2
            while PoojaService.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base}-{suffix}"
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)


class PoojaBooking(BaseModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        SCHEDULED = "SCHEDULED", "Scheduled"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        REFUNDED = "REFUNDED", "Refunded"

    booking_number = models.CharField(max_length=24, unique=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pooja_bookings",
    )
    service = models.ForeignKey(
        PoojaService, on_delete=models.PROTECT, related_name="bookings"
    )
    service_name_snapshot = models.CharField(max_length=180)
    category_name_snapshot = models.CharField(max_length=150)
    astrologer_price_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    platform_fee_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    preferred_date = models.DateField()
    confirmed_date = models.DateField(null=True, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    sankalp_details = models.JSONField(default=dict, blank=True)
    birth_details_encrypted = models.TextField(blank=True)
    special_instructions = models.TextField(blank=True)
    contact_name = models.CharField(max_length=150)
    contact_whatsapp = models.CharField(max_length=16)
    contact_email = models.EmailField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT
    )
    assigned_astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pooja_bookings",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "-created_at"]),
            models.Index(fields=["status", "preferred_date"]),
            models.Index(fields=["assigned_astrologer"]),
        ]

    def __str__(self):
        return self.booking_number


class PoojaBookingUpdate(UUIDModel, TimeStampedModel):
    """Customer-visible timeline entry; proof media lives in private storage."""

    booking = models.ForeignKey(
        PoojaBooking, on_delete=models.CASCADE, related_name="updates"
    )
    status_snapshot = models.CharField(max_length=20, blank=True, default="")
    title = models.CharField(max_length=150)
    note = models.TextField(blank=True, default="")
    proof_file = models.FileField(
        upload_to="pooja-proofs/%Y/%m/",
        storage=private_proof_storage,
        blank=True,
        max_length=255,
    )
    proof_original_name = models.CharField(max_length=255, blank=True, default="")
    is_visible_to_customer = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["booking", "-created_at"])]

    def __str__(self):
        return f"{self.booking_id} · {self.title}"
