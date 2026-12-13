from django.utils import timezone
from rest_framework import serializers

from .models import (
    BlogPost,
    ContactEnquiry,
    FAQ,
    LegalPage,
    PlatformSetting,
    Testimonial,
)


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = ("id", "group", "question", "answer", "sort_order")
        read_only_fields = fields


class FAQAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = (
            "id",
            "group",
            "question",
            "answer",
            "sort_order",
            "is_published",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class LegalPageSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = LegalPage
        fields = ("slug", "title", "version", "effective_date", "reviewed_by_legal")
        read_only_fields = fields


class LegalPageSerializer(LegalPageSummarySerializer):
    legal_review_pending = serializers.SerializerMethodField()

    class Meta(LegalPageSummarySerializer.Meta):
        fields = LegalPageSummarySerializer.Meta.fields + (
            "content",
            "legal_review_pending",
            "updated_at",
        )
        read_only_fields = fields

    def get_legal_review_pending(self, obj) -> bool:
        return not obj.reviewed_by_legal


class LegalPageAdminSerializer(serializers.ModelSerializer):
    legal_review_pending = serializers.SerializerMethodField()

    class Meta:
        model = LegalPage
        fields = (
            "id",
            "slug",
            "title",
            "content",
            "version",
            "effective_date",
            "reviewed_by_legal",
            "is_published",
            "sort_order",
            "legal_review_pending",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "legal_review_pending", "created_at", "updated_at")

    def get_legal_review_pending(self, obj) -> bool:
        return not obj.reviewed_by_legal


class ContactEnquirySerializer(serializers.ModelSerializer):
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = ContactEnquiry
        fields = ("id", "name", "phone", "email", "purpose", "message", "website")
        read_only_fields = ("id",)

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Please tell us a little more.")
        return value


class TestimonialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = ("id", "name", "location", "quote", "rating", "sort_order")
        read_only_fields = fields


class TestimonialAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = (
            "id",
            "name",
            "location",
            "quote",
            "rating",
            "sort_order",
            "is_published",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_rating(self, value):
        if value is not None and not 1 <= value <= 5:
            raise serializers.ValidationError("Choose a rating from 1 to 5.")
        return value


class ContactEnquiryAdminSerializer(serializers.ModelSerializer):
    purpose_label = serializers.CharField(
        source="get_purpose_display", read_only=True
    )
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ContactEnquiry
        fields = (
            "id",
            "name",
            "phone",
            "email",
            "purpose",
            "purpose_label",
            "message",
            "status",
            "status_label",
            "response",
            "resolved_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "name",
            "phone",
            "email",
            "purpose",
            "message",
            "purpose_label",
            "status_label",
            "created_at",
            "updated_at",
        )


class BlogPostSummarySerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = BlogPost
        fields = (
            "id",
            "category",
            "category_label",
            "title",
            "slug",
            "excerpt",
            "cover_image_url",
            "author_name",
            "published_at",
        )
        read_only_fields = fields


class BlogPostDetailSerializer(BlogPostSummarySerializer):
    related = serializers.SerializerMethodField()

    class Meta(BlogPostSummarySerializer.Meta):
        fields = BlogPostSummarySerializer.Meta.fields + (
            "content",
            "meta_title",
            "meta_description",
            "og_image_url",
            "updated_at",
            "related",
        )
        read_only_fields = fields

    def get_related(self, obj):
        posts = list(
            BlogPost.objects.filter(is_published=True, category=obj.category)
            .exclude(pk=obj.pk)
            .order_by("-published_at")[:3]
        )
        return BlogPostSummarySerializer(posts, many=True).data


class BlogPostWriteSerializer(serializers.ModelSerializer):
    # Optional: the admin viewset derives a unique slug from the title.
    slug = serializers.SlugField(required=False, allow_blank=True, max_length=200)

    class Meta:
        model = BlogPost
        fields = (
            "id",
            "category",
            "title",
            "slug",
            "excerpt",
            "content",
            "cover_image_url",
            "author_name",
            "meta_title",
            "meta_description",
            "og_image_url",
            "is_published",
            "published_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        published = attrs.get(
            "is_published", getattr(self.instance, "is_published", False)
        )
        published_at = attrs.get(
            "published_at", getattr(self.instance, "published_at", None)
        )
        if published and published_at is None:
            attrs["published_at"] = timezone.now()
        if not published:
            attrs["published_at"] = None
        return attrs


class PublicSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSetting
        fields = (
            "site_name",
            "tagline",
            "support_email",
            "support_phone",
            "whatsapp_number",
            "instagram_url",
            "address",
            "booking_hold_minutes",
            "consultation_cancel_hours",
            "hero_title",
            "hero_subtitle",
            "trust_stats",
        )
        read_only_fields = fields


class AdminSettingsSerializer(serializers.ModelSerializer):
    """Admin-editable platform settings (NFR-12)."""

    class Meta:
        model = PlatformSetting
        fields = PublicSettingsSerializer.Meta.fields
