from rest_framework import serializers

from .models import AstrologerAvailability, AstrologerException, AstrologerProfile


class AstrologerSummarySerializer(serializers.ModelSerializer):
    # Falls back to the account photo uploaded in account settings.
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = AstrologerProfile
        fields = (
            "id",
            "display_name",
            "slug",
            "photo_url",
            "experience_years",
            "languages",
            "specialisations",
            "consultation_modes",
            "rating_avg",
            "rating_count",
            "is_accepting_bookings",
        )
        read_only_fields = fields

    def get_photo_url(self, obj):
        return obj.photo_url or obj.user.avatar or ""


class AstrologerDetailSerializer(AstrologerSummarySerializer):
    services = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()
    min_price = serializers.SerializerMethodField()

    class Meta(AstrologerSummarySerializer.Meta):
        fields = AstrologerSummarySerializer.Meta.fields + (
            "bio",
            "public_email",
            "whatsapp",
            "timezone",
            "services",
            "categories",
            "min_price",
        )
        read_only_fields = fields

    def _services(self, obj):
        from apps.consultations.models import ConsultationService

        return ConsultationService.objects.filter(
            astrologer=obj, is_active=True, deleted_at__isnull=True
        ).select_related("category")

    def get_services(self, obj):
        from apps.consultations.serializers import ConsultationServiceSerializer

        return ConsultationServiceSerializer(self._services(obj), many=True).data

    def get_categories(self, obj):
        seen = {}
        for service in self._services(obj):
            seen[service.category.slug] = {
                "id": str(service.category_id),
                "name": service.category.name,
                "slug": service.category.slug,
            }
        return list(seen.values())

    def get_min_price(self, obj):
        prices = [service.price for service in self._services(obj)]
        return str(min(prices)) if prices else None


class AstrologerSelfSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = AstrologerProfile
        fields = (
            "id",
            "display_name",
            "slug",
            "photo_url",
            "bio",
            "experience_years",
            "languages",
            "specialisations",
            "consultation_modes",
            "verification_status",
            "is_accepting_bookings",
            "rating_avg",
            "rating_count",
            "timezone",
            "public_email",
            "whatsapp",
            "email",
            "phone",
            "avatar_url",
        )
        read_only_fields = (
            "id",
            "slug",
            "verification_status",
            "rating_avg",
            "rating_count",
            "avatar_url",
        )

    def get_avatar_url(self, obj):
        return obj.user.avatar or None

    def validate_consultation_modes(self, value):
        allowed = {choice[0] for choice in AstrologerProfile.Mode.choices}
        invalid = [item for item in value if item not in allowed]
        if invalid:
            raise serializers.ValidationError(
                f"Unknown consultation mode(s): {', '.join(invalid)}."
            )
        return value


class AdminAstrologerSerializer(AstrologerSelfSerializer):
    class Meta(AstrologerSelfSerializer.Meta):
        fields = AstrologerSelfSerializer.Meta.fields + ("user",)
        read_only_fields = AstrologerSelfSerializer.Meta.read_only_fields


class AstrologerAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = AstrologerAvailability
        fields = (
            "id",
            "weekday",
            "start_time",
            "end_time",
            "slot_minutes",
            "mode",
            "is_active",
        )

    def validate(self, attrs):
        if attrs["start_time"] >= attrs["end_time"]:
            raise serializers.ValidationError(
                {"end_time": ["End time must be after start time."]}
            )
        if attrs["slot_minutes"] not in {15, 30, 45, 60}:
            raise serializers.ValidationError(
                {"slot_minutes": ["Choose a 15, 30, 45 or 60 minute grid."]}
            )
        astrologer = self.context["astrologer"]
        duplicate = AstrologerAvailability.objects.filter(
            astrologer=astrologer,
            weekday=attrs["weekday"],
            start_time=attrs["start_time"],
            mode=attrs["mode"],
        )
        if self.instance is not None:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                {"start_time": ["An availability rule already starts at this time."]}
            )
        return attrs


class AstrologerExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AstrologerException
        fields = (
            "id",
            "date",
            "is_unavailable",
            "start_time",
            "end_time",
            "reason",
        )

    def validate(self, attrs):
        start = attrs.get("start_time")
        end = attrs.get("end_time")
        if (start is None) != (end is None):
            raise serializers.ValidationError(
                {"start_time": ["Provide both start and end, or neither for a full day."]}
            )
        if start and end and start >= end:
            raise serializers.ValidationError(
                {"end_time": ["End time must be after start time."]}
            )
        return attrs
