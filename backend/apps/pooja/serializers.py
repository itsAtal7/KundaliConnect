from datetime import date, timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.astrologers.serializers import AstrologerSummarySerializer

from .models import PoojaBooking, PoojaBookingUpdate, PoojaCategory, PoojaService
from .proofs import build_proof_token
from .services import reveal_birth_details


class PoojaCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PoojaCategory
        fields = ("id", "name", "slug", "description", "sort_order")
        read_only_fields = fields


class PoojaServiceSerializer(serializers.ModelSerializer):
    category = PoojaCategorySerializer(read_only=True)
    astrologer = serializers.SerializerMethodField()
    effective_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = PoojaService
        fields = (
            "id",
            "name",
            "slug",
            "category",
            "astrologer",
            "what_it_is",
            "traditional_significance",
            "suitable_for",
            "inclusions",
            "performed_at",
            "duration_text",
            "price",
            "discount_price",
            "effective_price",
            "what_customer_receives",
            "proof_policy",
            "image_url",
            "gallery",
            "is_active",
            "is_ujjain_special",
            "sort_order",
            "disclaimer",
        )
        read_only_fields = fields

    def get_astrologer(self, obj):
        """The astrologer who offers this pooja, when it has an owner."""
        if not obj.owner_id:
            return None
        from apps.astrologers.models import AstrologerProfile
        from apps.astrologers.serializers import AstrologerSummarySerializer

        profile = AstrologerProfile.objects.filter(user_id=obj.owner_id).first()
        if profile is None:
            return None
        return AstrologerSummarySerializer(profile).data


class PoojaServiceWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoojaService
        fields = (
            "id",
            "category",
            "name",
            "what_it_is",
            "traditional_significance",
            "suitable_for",
            "inclusions",
            "performed_at",
            "duration_text",
            "price",
            "discount_price",
            "what_customer_receives",
            "proof_policy",
            "image_url",
            "gallery",
            "is_active",
            "is_ujjain_special",
            "sort_order",
            "disclaimer",
        )

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate(self, attrs):
        price = attrs.get("price", getattr(self.instance, "price", None))
        discount = attrs.get(
            "discount_price", getattr(self.instance, "discount_price", None)
        )
        if discount is not None and price is not None and discount > price:
            raise serializers.ValidationError(
                {"discount_price": ["Discount cannot exceed the price."]}
            )
        return attrs


class PoojaBookingUpdateSerializer(serializers.ModelSerializer):
    proof_available = serializers.SerializerMethodField()
    proof_download_url = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = PoojaBookingUpdate
        fields = (
            "id",
            "status_snapshot",
            "title",
            "note",
            "proof_available",
            "proof_download_url",
            "proof_original_name",
            "created_by_name",
            "created_at",
        )
        read_only_fields = fields

    def get_proof_available(self, obj):
        return bool(obj.proof_file)

    def get_proof_download_url(self, obj):
        if not obj.proof_file:
            return None
        return f"/api/v1/pooja-bookings/{obj.booking_id}/updates/{obj.id}/proof/?token={build_proof_token(obj)}"

    def get_created_by_name(self, obj):
        return obj.created_by.full_name if obj.created_by else "Ujjain team"


class PoojaBookingListSerializer(serializers.ModelSerializer):
    payment_status = serializers.SerializerMethodField()
    assigned_astrologer = AstrologerSummarySerializer(read_only=True)

    class Meta:
        model = PoojaBooking
        fields = (
            "id",
            "booking_number",
            "status",
            "service_name_snapshot",
            "category_name_snapshot",
            "preferred_date",
            "confirmed_date",
            "venue",
            "total_amount",
            "currency",
            "payment_status",
            "assigned_astrologer",
            "created_at",
        )
        read_only_fields = fields

    def get_payment_status(self, obj):
        payment = obj.payments.order_by("-created_at").first()
        return payment.status if payment else None


class PoojaBookingDetailSerializer(PoojaBookingListSerializer):
    service_id = serializers.UUIDField(read_only=True)
    astrologer_price_snapshot = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    platform_fee_snapshot = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    sankalp = serializers.SerializerMethodField()
    birth_details = serializers.SerializerMethodField()
    updates = serializers.SerializerMethodField()
    viewer_can_manage = serializers.SerializerMethodField()
    viewer_can_cancel = serializers.SerializerMethodField()

    class Meta(PoojaBookingListSerializer.Meta):
        fields = PoojaBookingListSerializer.Meta.fields + (
            "service_id",
            "astrologer_price_snapshot",
            "platform_fee_snapshot",
            "contact_name",
            "contact_email",
            "contact_whatsapp",
            "sankalp",
            "birth_details",
            "special_instructions",
            "confirmed_date",
            "completed_at",
            "cancel_reason",
            "updates",
            "viewer_can_manage",
            "viewer_can_cancel",
            "updated_at",
        )
        read_only_fields = fields

    def _user(self):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return user if getattr(user, "is_authenticated", False) else None

    def _is_participant(self, obj):
        user = self._user()
        if user is None:
            return False
        return (
            user.role in {"SUPER_ADMIN", "ASTROLOGER"} or obj.customer_id == user.id
        )

    def get_sankalp(self, obj):
        if not self._is_participant(obj):
            return {}
        return obj.sankalp_details or {}

    def get_birth_details(self, obj):
        if not self._is_participant(obj):
            return {}
        return reveal_birth_details(obj)

    def get_updates(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        is_staff_viewer = bool(user and user.is_authenticated and user.role in {"SUPER_ADMIN", "ASTROLOGER"})
        updates = obj.updates.all()
        if not is_staff_viewer:
            updates = updates.filter(is_visible_to_customer=True)
        return PoojaBookingUpdateSerializer(updates, many=True).data

    def get_viewer_can_manage(self, obj):
        user = self._user()
        return bool(user and user.role in {"SUPER_ADMIN", "ASTROLOGER"})

    def get_viewer_can_cancel(self, obj):
        user = self._user()
        if user is None:
            return False
        if user.role in {"SUPER_ADMIN", "ASTROLOGER"}:
            return obj.status in {
                PoojaBooking.Status.PENDING_PAYMENT,
                PoojaBooking.Status.CONFIRMED,
                PoojaBooking.Status.SCHEDULED,
            }
        if obj.customer_id != user.id or obj.status not in {
            PoojaBooking.Status.PENDING_PAYMENT,
            PoojaBooking.Status.CONFIRMED,
            PoojaBooking.Status.SCHEDULED,
        }:
            return False
        reference = obj.confirmed_date or obj.preferred_date
        return reference - timezone.localdate() >= timedelta(
            hours=settings.POOJA_CANCEL_HOURS
        )


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    whatsapp = serializers.CharField(max_length=16)


class SankalpSerializer(serializers.Serializer):
    devotee_name = serializers.CharField(max_length=150)
    gotra = serializers.CharField(required=False, allow_blank=True, max_length=100)


class SankalpBirthSerializer(serializers.Serializer):
    date_of_birth = serializers.DateField(required=False)
    time_of_birth = serializers.TimeField(required=False, allow_null=True)
    birth_time_unknown = serializers.BooleanField(required=False, default=False)
    birth_place = serializers.CharField(required=False, allow_blank=True, max_length=200)

    def validate(self, attrs):
        if not attrs:
            return attrs
        if not attrs.get("date_of_birth") or not attrs.get("birth_place"):
            raise serializers.ValidationError(
                "Provide the birth date and place, or leave the birth details out."
            )
        if not attrs.get("birth_time_unknown") and not attrs.get("time_of_birth"):
            raise serializers.ValidationError(
                {"time_of_birth": ["Provide the birth time or mark it unknown."]}
            )
        return attrs


class PoojaBookingCreateSerializer(serializers.Serializer):
    service_id = serializers.UUIDField()
    preferred_date = serializers.DateField()
    sankalp_details = SankalpSerializer()
    birth_details = SankalpBirthSerializer(required=False)
    contact = ContactSerializer()
    special_instructions = serializers.CharField(
        required=False, allow_blank=True, max_length=2000
    )
    policy_acknowledged = serializers.BooleanField()

    def validate_preferred_date(self, value):
        today = timezone.localdate()
        if value < today:
            raise serializers.ValidationError("Choose today or a later date.")
        if value > today + timedelta(days=settings.BOOKING_HORIZON_DAYS):
            raise serializers.ValidationError(
                f"Preferred dates open up to {settings.BOOKING_HORIZON_DAYS} days ahead."
            )
        return value

    def validate_policy_acknowledged(self, value):
        if not value:
            raise serializers.ValidationError(
                "Please acknowledge the pooja policy and disclaimer."
            )
        return value


class PoojaStatusSerializer(serializers.Serializer):
    status = serializers.CharField(max_length=20)
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    confirmed_date = serializers.DateField(required=False)
    venue = serializers.CharField(required=False, allow_blank=True, max_length=200)


class PoojaAssignSerializer(serializers.Serializer):
    astrologer_id = serializers.UUIDField()


class PoojaUpdateCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    note = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    is_visible_to_customer = serializers.BooleanField(required=False, default=True)
