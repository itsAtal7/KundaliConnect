from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel


class PanchangCity(UUIDModel, TimeStampedModel):
    """An Indian city with the coordinates used for its Panchang."""

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    state = models.CharField(max_length=120)
    state_code = models.CharField(max_length=4, blank=True, default="")
    country = models.CharField(max_length=80, default="India")
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    elevation_m = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    is_popular = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Panchang cities"
        indexes = [
            models.Index(fields=["state", "is_active"]),
            models.Index(fields=["is_popular", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name}, {self.state}"


class PanchangTradition(UUIDModel, TimeStampedModel):
    """A named calculation tradition, so more traditions can be added later."""

    class Ayanamsa(models.TextChoices):
        LAHIRI = "LAHIRI", "Lahiri (Chitrapaksha)"
        RAMAN = "RAMAN", "B. V. Raman"
        KRISHNAMURTI = "KRISHNAMURTI", "Krishnamurti"
        YUKTESHWAR = "YUKTESHWAR", "Sri Yukteshwar"

    class MonthSystem(models.TextChoices):
        PURNIMANTA = "PURNIMANTA", "Purnimanta"
        AMANTA = "AMANTA", "Amanta"

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    ayanamsa = models.CharField(
        max_length=16, choices=Ayanamsa.choices, default=Ayanamsa.LAHIRI
    )
    month_system = models.CharField(
        max_length=12, choices=MonthSystem.choices, default=MonthSystem.PURNIMANTA
    )
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-is_default", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_default:
            PanchangTradition.objects.exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class PanchangDay(UUIDModel, TimeStampedModel):
    """A calculated Panchang day, stored so identical requests never recompute."""

    city = models.ForeignKey(
        PanchangCity, on_delete=models.CASCADE, related_name="panchang_days"
    )
    date = models.DateField()
    ayanamsa = models.CharField(max_length=16, default="LAHIRI")
    month_system = models.CharField(max_length=12, default="PURNIMANTA")
    payload = models.JSONField()
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["city", "date", "ayanamsa", "month_system"],
                name="unique_panchang_day",
            )
        ]
        indexes = [models.Index(fields=["date", "ayanamsa"])]

    def __str__(self):
        return f"{self.city.slug} {self.date} {self.ayanamsa}"


class Festival(BaseModel):
    """A festival or vrat rule, observed by Hindu month, paksha and tithi.

    Solar festivals use the Sun's sidereal ingress instead of a tithi.
    """

    class MonthSystem(models.TextChoices):
        PURNIMANTA = "PURNIMANTA", "Purnimanta"
        AMANTA = "AMANTA", "Amanta"

    class Paksha(models.TextChoices):
        SHUKLA = "SHUKLA", "Shukla"
        KRISHNA = "KRISHNA", "Krishna"
        BOTH = "BOTH", "Both pakshas"

    class TimingBasis(models.TextChoices):
        SUNRISE = "SUNRISE", "At sunrise"
        MIDDAY = "MIDDAY", "At midday"
        PRADOSH = "PRADOSH", "At pradosh"
        NISHITA = "NISHITA", "At nishita (midnight)"

    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    name_hi = models.CharField(max_length=160, blank=True, default="")
    description = models.TextField()
    description_hi = models.TextField(blank=True, default="")
    is_solar = models.BooleanField(default=False)
    solar_sign = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="0 = Aries ingress, 9 = Capricorn ingress.",
    )
    month_name = models.CharField(max_length=40, blank=True, default="")
    month_system = models.CharField(
        max_length=12, choices=MonthSystem.choices, default=MonthSystem.PURNIMANTA
    )
    paksha = models.CharField(
        max_length=8, choices=Paksha.choices, default=Paksha.SHUKLA
    )
    tithi = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(15)]
    )
    timing_basis = models.CharField(
        max_length=10, choices=TimingBasis.choices, default=TimingBasis.SUNRISE
    )
    is_vrat = models.BooleanField(default=False)
    regions = models.JSONField(
        default=list, blank=True, help_text="State names where this observance is regional."
    )
    regional_notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        indexes = [
            models.Index(fields=["is_active", "month_system", "month_name"]),
            models.Index(fields=["is_solar", "solar_sign"]),
        ]

    def __str__(self):
        return self.name
