from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel


class AstrologerProfile(BaseModel):
    """Public, bookable identity for a user with the ASTROLOGER role."""

    class Verification(models.TextChoices):
        PENDING = "PENDING", "Pending"
        VERIFIED = "VERIFIED", "Verified"
        SUSPENDED = "SUSPENDED", "Suspended"

    class Mode(models.TextChoices):
        VIDEO = "VIDEO", "Video call"
        PHONE = "PHONE", "Phone call"
        REPORT = "REPORT", "Written report"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="astrologer_profile",
    )
    display_name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True)
    photo_url = models.URLField(max_length=500, blank=True)
    bio = models.TextField(blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    languages = models.JSONField(default=list, blank=True)
    specialisations = models.JSONField(default=list, blank=True)
    consultation_modes = models.JSONField(default=list, blank=True)
    verification_status = models.CharField(
        max_length=20, choices=Verification.choices, default=Verification.PENDING
    )
    is_accepting_bookings = models.BooleanField(default=True)
    rating_avg = models.DecimalField(
        max_digits=3, decimal_places=2, null=True, blank=True
    )
    rating_count = models.PositiveIntegerField(default=0)
    timezone = models.CharField(max_length=40, default="Asia/Kolkata")
    public_email = models.EmailField(blank=True)
    whatsapp = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ["-rating_avg", "-experience_years", "display_name"]
        indexes = [
            models.Index(fields=["verification_status", "is_accepting_bookings"]),
        ]

    def __str__(self):
        return self.display_name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.display_name) or "astrologer"
            candidate = base
            suffix = 2
            while (
                AstrologerProfile.objects.filter(slug=candidate)
                .exclude(pk=self.pk)
                .exists()
            ):
                candidate = f"{base}-{suffix}"
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def is_verified(self) -> bool:
        return self.verification_status == self.Verification.VERIFIED

    @property
    def is_public(self) -> bool:
        return self.is_verified and self.user.is_active


class AstrologerAvailability(UUIDModel, TimeStampedModel):
    """Weekly recurring availability rule (weekday 0 = Monday, IST)."""

    WEEKDAYS = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]
    SLOT_CHOICES = [(15, "15 minutes"), (30, "30 minutes"), (45, "45 minutes"), (60, "60 minutes")]

    astrologer = models.ForeignKey(
        AstrologerProfile, on_delete=models.CASCADE, related_name="availability"
    )
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_minutes = models.PositiveSmallIntegerField(choices=SLOT_CHOICES, default=30)
    mode = models.CharField(
        max_length=10, choices=AstrologerProfile.Mode.choices, default="VIDEO"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["astrologer", "weekday", "start_time", "mode"],
                name="unique_availability_rule",
            ),
            models.CheckConstraint(
                check=models.Q(start_time__lt=models.F("end_time")),
                name="availability_start_before_end",
            ),
        ]

    def __str__(self):
        return f"{self.astrologer} · weekday {self.weekday} · {self.start_time}-{self.end_time}"


class AstrologerException(UUIDModel, TimeStampedModel):
    """Date-specific block; empty times mean the whole day is unavailable."""

    astrologer = models.ForeignKey(
        AstrologerProfile, on_delete=models.CASCADE, related_name="exceptions"
    )
    date = models.DateField()
    is_unavailable = models.BooleanField(default=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["date", "start_time"]
        indexes = [models.Index(fields=["astrologer", "date"])]
        constraints = [
            models.UniqueConstraint(
                fields=["astrologer", "date", "start_time"],
                name="unique_exception_slot",
            ),
        ]

    def __str__(self):
        return f"{self.astrologer} unavailable on {self.date}"
