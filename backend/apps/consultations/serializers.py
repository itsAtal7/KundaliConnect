from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.astrologers.serializers import AstrologerSummarySerializer

from .models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
    KundaliDetail,
)
from .reports import build_report_token


class ConsultationCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationCategory
        fields = (
            "id",
            "name",
            "slug",
            "short_description",
            "description",
            "icon",
            "sort_order",
        )
        read_only_fields = fields


class ConsultationServiceSerializer(serializers.ModelSerializer):
    category = ConsultationCategorySerializer(read_only=True)
    astrologer = AstrologerSummarySerializer(read_only=True)

    class Meta:
        model = ConsultationService
        fields = (
            "id",
            "title",
            "slug",
            "description",
            "mode",
            "duration_minutes",
            "price",
            "currency",
            "preparation_instructions",
            "category",
            "astrologer",
            "is_active",
        )
        read_only_fields = fields


class ConsultationServiceWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationService
        fields = (
            "id",
            "category",
            "title",
            "description",
            "mode",
            "duration_minutes",
            "price",
            "preparation_instructions",
            "is_active",
        )

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate_duration_minutes(self, value):
        if not 15 <= value <= 180:
            raise serializers.ValidationError(
                "Duration must be between 15 and 180 minutes."
            )
        return value


class PaymentSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    payment_number = serializers.CharField()
    status = serializers.CharField()
    amount = serializers.CharField()
    gateway_order_id = serializers.CharField(allow_null=True)
    configured = serializers.BooleanField()
    key_id = serializers.CharField(allow_blank=True)
    message = serializers.CharField(allow_blank=True)


class BookingListSerializer(serializers.ModelSerializer):
    astrologer = AstrologerSummarySerializer(read_only=True)
    payment_status = serializers.SerializerMethodField()
    starts_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = ConsultationBooking
        fields = (
            "id",
            "booking_number",
            "status",
            "service_title_snapshot",
            "category_name_snapshot",
            "mode",
            "starts_at",
            "starts_at_ist",
            "timezone",
            "total_amount",
            "currency",
            "astrologer",
            "payment_status",
            "created_at",
        )
        read_only_fields = fields

    def get_payment_status(self, obj):
        payment = obj.payments.order_by("-created_at").first()
        return payment.status if payment else None

    def get_starts_at_ist(self, obj):
        try:
            return obj.starts_at.astimezone(ZoneInfo(obj.timezone)).strftime(
                "%d %b %Y, %H:%M"
            )
        except Exception:  # pragma: no cover - bad stored timezone
            return obj.starts_at.isoformat()


class BookingDetailSerializer(BookingListSerializer):
    service_id = serializers.UUIDField(read_only=True)
    report_available = serializers.SerializerMethodField()
    report_download_url = serializers.SerializerMethodField()
    viewer_can_manage = serializers.SerializerMethodField()
    viewer_can_reschedule = serializers.SerializerMethodField()

    class Meta(BookingListSerializer.Meta):
        fields = BookingListSerializer.Meta.fields + (
            "service_id",
            "astrologer_price_snapshot",
            "platform_fee_snapshot",
            "contact_name",
            "contact_email",
            "contact_whatsapp",
            "preparation_instructions_snapshot",
            "meeting_link",
            "hold_expires_at",
            "reschedule_count",
            "cancel_reason",
            "completed_at",
            "report_available",
            "report_download_url",
            "viewer_can_manage",
            "viewer_can_reschedule",
            "updated_at",
        )
        read_only_fields = fields

    def _user(self):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return user if getattr(user, "is_authenticated", False) else None

    def get_report_available(self, obj):
        return bool(obj.report_file)

    def get_report_download_url(self, obj):
        if not obj.report_file:
            return None
        return f"/api/v1/bookings/{obj.id}/report/?token={build_report_token(obj)}"

    def get_viewer_can_manage(self, obj):
        user = self._user()
        if user is None:
            return False
        if user.role == "SUPER_ADMIN":
            return True
        return user.role == "ASTROLOGER" and obj.astrologer.user_id == user.id

    def get_viewer_can_reschedule(self, obj):
        user = self._user()
        if user is None:
            return False
        is_owner = obj.customer_id == user.id
        is_manager = user.role == "SUPER_ADMIN" or (
            user.role == "ASTROLOGER" and obj.astrologer.user_id == user.id
        )
        if not (is_owner or is_manager):
            return False
        if obj.status not in {
            ConsultationBooking.Status.CONFIRMED,
            ConsultationBooking.Status.RESCHEDULED,
        }:
            return False
        if obj.reschedule_count >= settings.MAX_RESCHEDULES:
            return False
        if is_owner and obj.starts_at - timezone.now() < timedelta(
            hours=settings.CONSULTATION_RESCHEDULE_HOURS
        ):
            return False
        return True


class BirthDetailsSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    date_of_birth = serializers.DateField()
    time_of_birth = serializers.TimeField(required=False, allow_null=True)
    birth_time_unknown = serializers.BooleanField(default=False)
    birth_place = serializers.CharField(max_length=200)
    current_location = serializers.CharField(
        max_length=200, required=False, allow_blank=True
    )
    gender = serializers.ChoiceField(
        choices=["FEMALE", "MALE", "OTHER"], required=False, allow_blank=True
    )
    extra_answers = serializers.DictField(required=False)

    def validate(self, attrs):
        if not attrs.get("birth_time_unknown") and attrs.get("time_of_birth") is None:
            raise serializers.ValidationError(
                {
                    "time_of_birth": [
                        "Birth time is required unless you mark it as unknown."
                    ]
                }
            )
        return attrs


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    whatsapp = serializers.CharField(max_length=16)


class BookingCreateSerializer(serializers.Serializer):
    service_id = serializers.UUIDField()
    slot_id = serializers.UUIDField()
    birth_details = BirthDetailsSerializer()
    questions = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    contact = ContactSerializer()
    policy_acknowledged = serializers.BooleanField()

    def validate_policy_acknowledged(self, value):
        if not value:
            raise serializers.ValidationError(
                "Please acknowledge the consultation policy and disclaimer."
            )
        return value


class BookingRescheduleSerializer(serializers.Serializer):
    new_slot_id = serializers.UUIDField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class KundaliSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    birth_place = serializers.CharField(read_only=True)
    current_location = serializers.CharField(read_only=True)
    questions = serializers.CharField(read_only=True)

    class Meta:
        model = KundaliDetail
        fields = (
            "full_name",
            "date_of_birth",
            "time_of_birth",
            "birth_time_unknown",
            "birth_place",
            "current_location",
            "gender",
            "questions",
            "extra_answers",
        )
        read_only_fields = fields
