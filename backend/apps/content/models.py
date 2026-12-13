from django.conf import settings
from django.db import models

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel


class FAQ(UUIDModel, TimeStampedModel):
    class Group(models.TextChoices):
        CONSULTATION = "CONSULTATION", "Consultation"
        POOJA = "POOJA", "Pooja & Anushthan"
        PRODUCTS = "PRODUCTS", "Products"
        GENERAL = "GENERAL", "General"

    group = models.CharField(max_length=20, choices=Group.choices)
    question = models.CharField(max_length=300)
    answer = models.TextField()
    sort_order = models.IntegerField(default=0)
    is_published = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["group", "sort_order"]
        verbose_name = "FAQ"

    def __str__(self):
        return self.question


class LegalPage(UUIDModel, TimeStampedModel):
    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    version = models.CharField(max_length=20, default="1.0")
    effective_date = models.DateField(null=True, blank=True)
    reviewed_by_legal = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class BlogPost(BaseModel):
    """Knowledge Centre post (FR-SITE-04). Drafts never show in public lists."""

    class Category(models.TextChoices):
        ASTROLOGY = "ASTROLOGY", "Astrology"
        UJJAIN = "UJJAIN", "Ujjain & Spirituality"
        POOJA = "POOJA", "Pooja & Remedies"
        PRODUCTS = "PRODUCTS", "Spiritual Products"

    category = models.CharField(max_length=20, choices=Category.choices)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    excerpt = models.CharField(max_length=300, blank=True, default="")
    content = models.TextField()
    cover_image_url = models.URLField(blank=True, default="")
    author_name = models.CharField(max_length=120, blank=True, default="")
    meta_title = models.CharField(max_length=200, blank=True, default="")
    meta_description = models.CharField(max_length=300, blank=True, default="")
    og_image_url = models.URLField(blank=True, default="")
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-published_at", "-created_at"]
        indexes = [models.Index(fields=["is_published", "-published_at"])]

    def __str__(self):
        return self.title


class ContactEnquiry(BaseModel):
    class Purpose(models.TextChoices):
        KUNDALI_CONSULTATION = "KUNDALI_CONSULTATION", "Kundali consultation"
        POOJA_ANUSHTHAN = "POOJA_ANUSHTHAN", "Pooja & Anushthan"
        PRODUCT_ENQUIRY = "PRODUCT_ENQUIRY", "Product enquiry"
        ORDER_SUPPORT = "ORDER_SUPPORT", "Order support"
        GENERAL = "GENERAL", "General"

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        RESOLVED = "RESOLVED", "Resolved"
        SPAM = "SPAM", "Spam"

    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=16)
    email = models.EmailField()
    purpose = models.CharField(max_length=30, choices=Purpose.choices)
    message = models.TextField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.NEW)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    response = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        verbose_name_plural = "contact enquiries"

    def __str__(self):
        return f"{self.name} · {self.purpose}"


class Testimonial(UUIDModel, TimeStampedModel):
    """A real customer quote. Admins publish only quotes they have permission to use."""

    name = models.CharField(max_length=120)
    location = models.CharField(max_length=120, blank=True, default="")
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["sort_order", "-created_at"]

    def __str__(self):
        return f"{self.name} · {self.quote[:40]}"


class PlatformSetting(TimeStampedModel):
    """Singleton row for admin-managed brand and public contact settings."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    site_name = models.CharField(max_length=80, default="Kundali Connect")
    tagline = models.CharField(
        max_length=200, default="Authentic Spiritual Services · Rooted in Ujjain"
    )
    support_email = models.EmailField(default="support@ujjain-astro.com")
    support_phone = models.CharField(max_length=16, default="+919876543210")
    whatsapp_number = models.CharField(max_length=16, default="+919876543210")
    instagram_url = models.URLField(blank=True, default="")
    address = models.TextField(
        default="Mahakal Marg, Near Ram Ghat, Ujjain, Madhya Pradesh — 456001"
    )
    booking_hold_minutes = models.PositiveSmallIntegerField(default=15)
    consultation_cancel_hours = models.PositiveSmallIntegerField(default=24)
    hero_title = models.CharField(max_length=200, blank=True, default="")
    hero_subtitle = models.TextField(blank=True, default="")
    trust_stats = models.JSONField(default=dict, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        verbose_name = "platform setting"

    @classmethod
    def load(cls) -> "PlatformSetting":
        instance, _ = cls.objects.get_or_create(pk=1)
        return instance

    def __str__(self):
        return self.site_name
