from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Address

from .models import (
    AstrologerReview,
    Order,
    OrderItem,
    OrderStatusHistory,
    ProductReview,
    Shipment,
)
from .reviews import mask_reviewer


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = (
            "id",
            "label",
            "recipient_name",
            "phone",
            "line1",
            "line2",
            "landmark",
            "city",
            "state",
            "pincode",
            "country",
            "is_default",
        )

    def validate_pincode(self, value):
        if len(value) != 6 or not value.isdigit():
            raise serializers.ValidationError("Enter a 6-digit pincode.")
        return value


class CartAddSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=99, default=1)


class CartUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=0, max_value=99)


class CartMergeSerializer(serializers.Serializer):
    cart_token = serializers.CharField(max_length=64)


class CheckoutContactSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=16)


class CheckoutSerializer(serializers.Serializer):
    address_id = serializers.UUIDField(required=False)
    shipping_address = serializers.DictField(required=False)
    contact = CheckoutContactSerializer(required=False)
    customer_note = serializers.CharField(
        required=False, allow_blank=True, max_length=2000
    )
    cart_token = serializers.CharField(required=False, allow_blank=True, max_length=64)
    payment_method = serializers.ChoiceField(choices=["RAZORPAY"], default="RAZORPAY")

    def validate(self, attrs):
        if not attrs.get("address_id") and not attrs.get("shipping_address"):
            raise serializers.ValidationError(
                {"shipping_address": ["Provide a shipping address."]}
            )
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    can_review = serializers.SerializerMethodField()
    review_status = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product_id",
            "product_name_snapshot",
            "sku_snapshot",
            "product_slug_snapshot",
            "unit_price_snapshot",
            "quantity",
            "line_total",
            "platform_fee_snapshot",
            "gst_rate_snapshot",
            "image_url_snapshot",
            "owner_name_snapshot",
            "can_review",
            "review_status",
        )
        read_only_fields = fields

    def _review(self, obj):
        return ProductReview.objects.filter(
            product=obj.product, user=obj.order.customer
        ).first()

    def get_can_review(self, obj):
        if (
            obj.order.status != Order.Status.DELIVERED
            or obj.product is None
            or obj.order.customer is None
        ):
            return False
        return self._review(obj) is None

    def get_review_status(self, obj):
        review = self._review(obj)
        return review.status if review else None


class ShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = (
            "carrier",
            "awb",
            "tracking_url",
            "status",
            "shipped_at",
            "delivered_at",
            "expected_delivery",
            "events",
        )
        read_only_fields = fields


class OrderHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ("from_status", "to_status", "note", "created_at")
        read_only_fields = fields


class OrderListSerializer(serializers.ModelSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "status",
            "payment_status",
            "grand_total",
            "currency",
            "item_count",
            "created_at",
            "placed_at",
        )
        read_only_fields = fields

    def get_item_count(self, obj):
        return sum(item.quantity for item in obj.items.all())


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    shipment = serializers.SerializerMethodField()
    history = OrderHistorySerializer(many=True, read_only=True)
    refunds = serializers.SerializerMethodField()
    invoice_available = serializers.SerializerMethodField()
    viewer_can_cancel = serializers.SerializerMethodField()
    viewer_can_return = serializers.SerializerMethodField()

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + (
            "contact_email",
            "contact_phone",
            "subtotal",
            "discount_total",
            "shipping_total",
            "platform_fee_total",
            "tax_total",
            "shipping_address_snapshot",
            "customer_note",
            "cancelled_at",
            "cancel_reason",
            "items",
            "shipment",
            "history",
            "refunds",
            "invoice_available",
            "viewer_can_cancel",
            "viewer_can_return",
            "updated_at",
        )
        read_only_fields = fields

    def get_shipment(self, obj):
        shipment = getattr(obj, "shipment", None)
        return ShipmentSerializer(shipment).data if shipment else None

    def get_refunds(self, obj):
        from apps.payments.serializers import RefundSerializer

        return RefundSerializer(obj.refunds.all(), many=True).data

    def get_invoice_available(self, obj):
        return obj.payment_status in {
            Order.PaymentStatus.PAID,
            Order.PaymentStatus.PARTIALLY_REFUNDED,
            Order.PaymentStatus.REFUNDED,
        }

    def get_viewer_can_cancel(self, obj):
        return obj.status in {
            Order.Status.PENDING_PAYMENT,
            Order.Status.CONFIRMED,
            Order.Status.PROCESSING,
            Order.Status.PACKED,
        }

    def get_viewer_can_return(self, obj):
        if obj.status != Order.Status.DELIVERED:
            return False
        shipment = getattr(obj, "shipment", None)
        delivered = shipment.delivered_at if shipment else None
        if delivered is None:
            return False
        return (timezone.now() - delivered).days <= settings.RETURN_WINDOW_DAYS


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.CharField(max_length=20)
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ShipmentCreateSerializer(serializers.Serializer):
    carrier = serializers.CharField(max_length=80)
    awb = serializers.CharField(required=False, allow_blank=True, max_length=60)
    tracking_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    expected_delivery = serializers.DateField(required=False)
    weight_grams = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )


class ReturnRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000)


class PublicReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()
    verified_purchase = serializers.SerializerMethodField()

    class Meta:
        model = ProductReview
        fields = (
            "id",
            "rating",
            "title",
            "body",
            "reviewer_name",
            "verified_purchase",
            "created_at",
        )
        read_only_fields = fields

    def get_reviewer_name(self, obj):
        return mask_reviewer(obj.user.full_name)

    def get_verified_purchase(self, obj):
        return obj.order_item_id is not None


class ProductReviewWriteSerializer(serializers.Serializer):
    order_item_id = serializers.UUIDField(required=False)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(required=False, allow_blank=True, max_length=120)
    body = serializers.CharField(max_length=2000)

    def validate_body(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Review text is required.")
        return value


class AstrologerReviewWriteSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(required=False, allow_blank=True, max_length=120)
    body = serializers.CharField(max_length=2000)

    def validate_body(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Review text is required.")
        return value


class AstrologerReviewPublicSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = AstrologerReview
        fields = ("id", "rating", "title", "body", "reviewer_name", "created_at")
        read_only_fields = fields

    def get_reviewer_name(self, obj):
        return mask_reviewer(obj.user.full_name)


class ReviewModerationSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()
    product = serializers.SerializerMethodField()
    order_number = serializers.SerializerMethodField()

    class Meta:
        model = ProductReview
        fields = (
            "id",
            "product",
            "order_number",
            "rating",
            "title",
            "body",
            "reviewer_name",
            "status",
            "moderator_note",
            "created_at",
            "moderated_at",
        )
        read_only_fields = fields

    def get_reviewer_name(self, obj):
        return mask_reviewer(obj.user.full_name)

    def get_product(self, obj):
        return {
            "id": str(obj.product_id),
            "name": obj.product.name,
            "slug": obj.product.slug,
        }

    def get_order_number(self, obj):
        return (
            obj.order_item.order.order_number if obj.order_item_id is not None else None
        )


class ReviewModerateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["APPROVED", "REJECTED"])
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class AstrologerReviewModerationSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()
    astrologer = serializers.SerializerMethodField()

    class Meta:
        model = AstrologerReview
        fields = (
            "id",
            "astrologer",
            "rating",
            "title",
            "body",
            "reviewer_name",
            "status",
            "moderator_note",
            "created_at",
            "moderated_at",
        )
        read_only_fields = fields

    def get_reviewer_name(self, obj):
        return mask_reviewer(obj.user.full_name)

    def get_astrologer(self, obj):
        return {
            "id": str(obj.astrologer_id),
            "display_name": obj.astrologer.display_name,
            "slug": obj.astrologer.slug,
        }


class TrackOrderSerializer(serializers.Serializer):
    order_number = serializers.CharField(max_length=20)
    contact = serializers.CharField(max_length=150)
