from rest_framework import serializers

from .models import Payment, Refund


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = (
            "id",
            "payment_number",
            "purpose",
            "amount",
            "currency",
            "status",
            "gateway",
            "method",
            "gateway_order_id",
            "gateway_payment_id",
            "failure_code",
            "failure_reason",
            "verified_at",
            "created_at",
        )
        read_only_fields = fields


class PaymentVerifySerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.CharField(max_length=255)


class RefundSerializer(serializers.ModelSerializer):
    payment_number = serializers.CharField(source="payment.payment_number", read_only=True)

    class Meta:
        model = Refund
        fields = (
            "id",
            "refund_number",
            "payment_number",
            "amount",
            "currency",
            "reason",
            "status",
            "method",
            "gateway_refund_id",
            "processed_at",
            "created_at",
        )
        read_only_fields = fields


class RefundCreateSerializer(serializers.Serializer):
    payment_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False
    )
    reason = serializers.CharField(max_length=2000)
    manual = serializers.BooleanField(default=False)
