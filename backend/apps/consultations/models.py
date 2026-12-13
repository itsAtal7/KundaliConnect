from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from apps.common.encryption import decrypt, encrypt
from apps.common.models import BaseModel, TimeStampedModel, UUIDModel

from .reports import private_report_storage


class ConsultationCategory(UUIDModel, TimeStampedModel):
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True)
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "consultation categories"

    def __str__(self):
        return self.name


class ConsultationService(BaseModel):
    astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        on_delete=models.CASCADE,
        related_name="services",
    )
    category = models.ForeignKey(
        ConsultationCategory, on_delete=models.PROTECT, related_name="services"
    )
    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170)
    description = models.TextField(blank=True)
    mode = models.CharField(
        max_length=10,
        choices=[
            ("VIDEO", "Video call"),
            ("PHONE", "Phone call"),
            ("REPORT", "Written report"),
        ],
    )
    duration_minutes = models.PositiveSmallIntegerField(default=45)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    preparation_instructions = models.TextField(blank=True)
    platform_fee_override = models.JSONField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["price"]
        constraints = [
            models.UniqueConstraint(
                fields=["astrologer", "slug"], name="unique_service_slug_per_astrologer"
            ),
            models.CheckConstraint(
                check=models.Q(price__gt=0), name="consultation_service_price_positive"
            ),
            models.CheckConstraint(
                check=models.Q(duration_minutes__gte=15)
                & models.Q(duration_minutes__lte=180),
                name="consultation_service_duration_range",
            ),
        ]
        indexes = [
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["astrologer", "is_active"]),
        ]

    def __str__(self):
        return f"{self.astrologer} · {self.title}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or "consultation"
            candidate = base
            suffix = 2
            while (
                ConsultationService.objects.filter(
                    astrologer=self.astrologer, slug=candidate
                )
                .exclude(pk=self.pk)
                .exists()
            ):
                candidate = f"{base}-{suffix}"
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)


class ConsultationSlot(UUIDModel, TimeStampedModel):
    """Materialised bookable instant; the partial unique index prevents clashes."""

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        HELD = "HELD", "Held"
        BOOKED = "BOOKED", "Booked"
        BLOCKED = "BLOCKED", "Blocked"

    astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        on_delete=models.CASCADE,
        related_name="consultation_slots",
    )
    service = models.ForeignKey(
        ConsultationService, on_delete=models.CASCADE, related_name="slots"
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.AVAILABLE, db_index=True
    )
    booking = models.ForeignKey(
        "consultations.ConsultationBooking",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="slots",
    )
    held_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["astrologer", "service", "starts_at"],
                name="unique_service_slot",
            ),
            models.UniqueConstraint(
                fields=["astrologer", "starts_at"],
                condition=models.Q(status__in=["HELD", "BOOKED"]),
                name="unique_astrologer_slot_when_committed",
            ),
            models.CheckConstraint(
                check=models.Q(ends_at__gt=models.F("starts_at")),
                name="consultation_slot_end_after_start",
            ),
        ]
        indexes = [
            models.Index(fields=["astrologer", "starts_at", "status"]),
        ]

    def __str__(self):
        return f"{self.astrologer} · {self.starts_at.isoformat()} · {self.status}"


class ConsultationBooking(BaseModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        RESCHEDULED = "RESCHEDULED", "Rescheduled"
        NO_SHOW = "NO_SHOW", "No show"
        REFUNDED = "REFUNDED", "Refunded"

    booking_number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="consultation_bookings",
    )
    astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        on_delete=models.PROTECT,
        related_name="consultation_bookings",
    )
    service = models.ForeignKey(
        ConsultationService, on_delete=models.PROTECT, related_name="bookings"
    )
    category_name_snapshot = models.CharField(max_length=150)
    service_title_snapshot = models.CharField(max_length=150)
    mode = models.CharField(max_length=10)
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=40, default="Asia/Kolkata")
    astrologer_price_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    platform_fee_snapshot = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING_PAYMENT,
        db_index=True,
    )
    contact_name = models.CharField(max_length=150)
    contact_email = models.EmailField()
    contact_whatsapp = models.CharField(max_length=16)
    meeting_link = models.URLField(max_length=500, blank=True)
    report_file = models.FileField(
        upload_to="consultation_reports/%Y/%m",
        storage=private_report_storage,
        blank=True,
    )
    astrologer_notes = models.TextField(blank=True)
    preparation_instructions_snapshot = models.TextField(blank=True)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    reschedule_count = models.PositiveSmallIntegerField(default=0)
    cancel_reason = models.TextField(blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cancelled_consultations",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "-created_at"]),
            models.Index(fields=["astrologer", "starts_at"]),
            models.Index(fields=["status", "starts_at"]),
        ]

    def __str__(self):
        return self.booking_number

    @property
    def is_hold_expired(self) -> bool:
        return bool(
            self.status == self.Status.PENDING_PAYMENT
            and self.hold_expires_at
            and self.hold_expires_at <= timezone.now()
        )


class KundaliDetail(TimeStampedModel):
    """Sensitive birth data, encrypted at rest (ADR-009, BR-036)."""

    booking = models.OneToOneField(
        ConsultationBooking, on_delete=models.CASCADE, related_name="kundali"
    )
    full_name_encrypted = models.TextField()
    birth_place_encrypted = models.TextField()
    current_location_encrypted = models.TextField(blank=True, default="")
    questions_encrypted = models.TextField(blank=True, default="")
    date_of_birth = models.DateField()
    time_of_birth = models.TimeField(null=True, blank=True)
    birth_time_unknown = models.BooleanField(default=False)
    gender = models.CharField(
        max_length=10,
        choices=[("FEMALE", "Female"), ("MALE", "Male"), ("OTHER", "Other")],
        blank=True,
        default="",
    )
    extra_answers = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Kundali detail"

    @staticmethod
    def encrypt_value(value: str) -> str:
        return encrypt(value or "")

    @staticmethod
    def decrypt_value(value: str) -> str:
        if not value:
            return ""
        return decrypt(value)

    @property
    def full_name(self) -> str:
        return self.decrypt_value(self.full_name_encrypted)

    @property
    def birth_place(self) -> str:
        return self.decrypt_value(self.birth_place_encrypted)

    @property
    def current_location(self) -> str:
        return self.decrypt_value(self.current_location_encrypted)

    @property
    def questions(self) -> str:
        return self.decrypt_value(self.questions_encrypted)


class BookingReschedule(UUIDModel, TimeStampedModel):
    booking = models.ForeignKey(
        ConsultationBooking, on_delete=models.CASCADE, related_name="reschedules"
    )
    from_start = models.DateTimeField()
    to_start = models.DateTimeField()
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.TextField(blank=True)
