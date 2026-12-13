import hashlib
import hmac
import json
from datetime import time, timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.astrologers.models import AstrologerAvailability, AstrologerProfile
from apps.catalogue.models import Category, Product
from apps.consultations.models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
    ConsultationSlot,
)
from apps.consultations.services import generate_slots
from apps.notifications.models import Notification

from apps.orders.models import Order, OrderItem

from .models import Commission, CommissionRule, Payment, PaymentWebhookEvent, Refund
from .refunds import create_refund, reconciliation_report
from .services import resolve_platform_fee

PASSWORD = "Saffron!2345"
RZP = {
    "RAZORPAY_KEY_ID": "rzp_test_key",
    "RAZORPAY_KEY_SECRET": "rzp_test_secret",
    "RAZORPAY_WEBHOOK_SECRET": "whsec_test",
}
ORDER = {"id": "order_test_1", "amount": 110000, "currency": "INR", "status": "created"}


def signature(order_id, payment_id, secret="rzp_test_secret"):
    return hmac.new(
        secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    ).hexdigest()


class PaymentBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            email="asha@example.com",
            password=PASSWORD,
            full_name="Asha",
            is_email_verified=True,
        )
        astro_user = User.objects.create_user(
            email="ravi@example.com",
            password=PASSWORD,
            full_name="Ravi",
            role=User.Role.ASTROLOGER,
        )
        self.astrologer = AstrologerProfile.objects.create(
            user=astro_user,
            display_name="Pandit Ravi",
            verification_status=AstrologerProfile.Verification.VERIFIED,
            consultation_modes=["VIDEO"],
        )
        category = ConsultationCategory.objects.create(
            name="Career", slug="career", sort_order=1
        )
        self.service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=category,
            title="45-min Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
        )
        for weekday in range(7):
            AstrologerAvailability.objects.create(
                astrologer=self.astrologer,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(18, 0),
                slot_minutes=60,
                mode="VIDEO",
            )
        date = (timezone.now() + timedelta(days=3)).date()
        self.slot = generate_slots(self.astrologer, self.service, date)[0]
        self.client.force_authenticate(self.customer)

    def make_booking(self, create_order=ORDER):
        with patch("apps.payments.gateway.create_order", return_value=create_order):
            response = self.client.post(
                "/api/v1/bookings/",
                {
                    "service_id": str(self.service.id),
                    "slot_id": self.slot["id"],
                    "birth_details": {
                        "full_name": "Asha Verma",
                        "date_of_birth": "1994-07-12",
                        "time_of_birth": "06:45",
                        "birth_place": "Ujjain",
                    },
                    "questions": "Career?",
                    "contact": {
                        "name": "Asha",
                        "email": "asha@example.com",
                        "whatsapp": "+919876543210",
                    },
                    "policy_acknowledged": True,
                },
                format="json",
            )
        assert response.status_code == 201, response.json()
        return response.json()["data"]


class FeeResolutionTests(PaymentBase):
    def test_default_fee_is_ten_percent_on_top(self):
        fee, snapshot = resolve_platform_fee(1000, astrologer=self.astrologer)
        assert str(fee) == "100.00"
        assert snapshot["source"] == "default"

    def test_global_rule_overrides_default(self):
        CommissionRule.objects.create(
            scope=CommissionRule.Scope.GLOBAL,
            fee_type=CommissionRule.FeeType.PERCENT,
            value="12.50",
        )
        fee, _ = resolve_platform_fee(1000, astrologer=self.astrologer)
        assert str(fee) == "125.00"

    def test_astrologer_override_wins(self):
        CommissionRule.objects.create(
            scope=CommissionRule.Scope.GLOBAL,
            fee_type=CommissionRule.FeeType.PERCENT,
            value="12.50",
        )
        CommissionRule.objects.create(
            scope=CommissionRule.Scope.ASTROLOGER,
            scope_id=self.astrologer.id,
            fee_type=CommissionRule.FeeType.FLAT,
            value="50.00",
        )
        fee, snapshot = resolve_platform_fee(1000, astrologer=self.astrologer)
        assert str(fee) == "50.00"
        assert snapshot["scope"] == "ASTROLOGER"


class PaymentIntentTests(PaymentBase):
    def test_unconfigured_gateway_returns_explicit_state(self):
        data = self.make_booking()
        assert data["payment"]["configured"] is False
        assert "not configured" in data["payment"]["message"]

        payment = Payment.objects.get(pk=data["payment"]["id"])
        assert payment.status == Payment.Status.CREATED
        assert payment.failure_code == "PAYMENT_NOT_CONFIGURED"
        assert str(payment.amount) == data["total_amount"]

    @override_settings(**RZP)
    def test_configured_gateway_creates_razorpay_order(self):
        data = self.make_booking()
        assert data["payment"]["configured"] is True
        assert data["payment"]["gateway_order_id"] == "order_test_1"
        assert data["payment"]["key_id"] == "rzp_test_key"

        payment = Payment.objects.get(pk=data["payment"]["id"])
        assert payment.status == Payment.Status.PENDING
        assert payment.raw_response["order"]["id"] == "order_test_1"


@override_settings(**RZP)
class PaymentVerificationTests(PaymentBase):
    def test_signature_verification_confirms_booking_once(self):
        data = self.make_booking()
        payment_id = data["payment"]["id"]
        signature_value = signature("order_test_1", "pay_test_1")
        captured = {
            "id": "pay_test_1",
            "order_id": "order_test_1",
            "amount": 110000,
            "currency": "INR",
            "status": "captured",
            "method": "upi",
        }

        with patch("apps.payments.gateway.fetch_payment", return_value=captured):
            response = self.client.post(
                f"/api/v1/payments/{payment_id}/verify/",
                {
                    "razorpay_order_id": "order_test_1",
                    "razorpay_payment_id": "pay_test_1",
                    "razorpay_signature": signature_value,
                },
                format="json",
            )

        assert response.status_code == 200, response.json()
        assert response.json()["data"]["status"] == "PAID"

        booking = ConsultationBooking.objects.get(pk=data["id"])
        assert booking.status == ConsultationBooking.Status.CONFIRMED
        slot = ConsultationSlot.objects.get(pk=self.slot["id"])
        assert slot.status == ConsultationSlot.Status.BOOKED
        assert slot.held_until is None

        payment = Payment.objects.get(pk=payment_id)
        assert payment.verified_at is not None
        assert payment.gateway_payment_id == "pay_test_1"
        assert Commission.objects.filter(consultation_booking=booking).count() == 1
        assert Notification.objects.filter(
            user=self.customer, type="booking.confirmed"
        ).exists()

        # Replaying verify must be a no-op, not a second fulfilment.
        with patch("apps.payments.gateway.fetch_payment", return_value=captured):
            replay = self.client.post(
                f"/api/v1/payments/{payment_id}/verify/",
                {
                    "razorpay_order_id": "order_test_1",
                    "razorpay_payment_id": "pay_test_1",
                    "razorpay_signature": signature_value,
                },
                format="json",
            )
        assert replay.status_code == 200
        assert Commission.objects.filter(consultation_booking=booking).count() == 1

    def test_invalid_signature_is_rejected(self):
        data = self.make_booking()
        response = self.client.post(
            f"/api/v1/payments/{data['payment']['id']}/verify/",
            {
                "razorpay_order_id": "order_test_1",
                "razorpay_payment_id": "pay_test_1",
                "razorpay_signature": "deadbeef",
            },
            format="json",
        )
        assert response.status_code == 400
        assert response.json()["code"] == "PAYMENT_SIGNATURE_INVALID"
        assert Payment.objects.get(pk=data["payment"]["id"]).status == Payment.Status.PENDING

    def test_captured_amount_must_match_booking_total(self):
        data = self.make_booking()
        captured = {
            "id": "pay_test_1",
            "order_id": "order_test_1",
            "amount": 1,
            "status": "captured",
        }
        with patch("apps.payments.gateway.fetch_payment", return_value=captured):
            response = self.client.post(
                f"/api/v1/payments/{data['payment']['id']}/verify/",
                {
                    "razorpay_order_id": "order_test_1",
                    "razorpay_payment_id": "pay_test_1",
                    "razorpay_signature": signature("order_test_1", "pay_test_1"),
                },
                format="json",
            )
        assert response.status_code == 422
        assert response.json()["code"] == "PAYMENT_FAILED"
        assert (
            ConsultationBooking.objects.get(pk=data["id"]).status
            == ConsultationBooking.Status.PENDING_PAYMENT
        )

    def test_customer_cannot_verify_someone_elses_payment(self):
        data = self.make_booking()
        intruder = User.objects.create_user(
            email="bob@example.com",
            password=PASSWORD,
            full_name="Bob",
            is_email_verified=True,
        )
        self.client.force_authenticate(intruder)
        response = self.client.post(
            f"/api/v1/payments/{data['payment']['id']}/verify/",
            {
                "razorpay_order_id": "order_test_1",
                "razorpay_payment_id": "pay_test_1",
                "razorpay_signature": signature("order_test_1", "pay_test_1"),
            },
            format="json",
        )
        assert response.status_code == 404


@override_settings(**RZP)
class WebhookTests(PaymentBase):
    def _post_webhook(self, payload, event_id="evt_test_1", secret="whsec_test"):
        raw = json.dumps(payload).encode()
        sig = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return self.client.post(
            "/api/v1/webhooks/razorpay/",
            data=raw,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
            HTTP_X_RAZORPAY_EVENT_ID=event_id,
        )

    def test_webhook_confirms_booking_and_is_idempotent(self):
        data = self.make_booking()
        payload = {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_webhook_1",
                        "order_id": "order_test_1",
                        "amount": 110000,
                        "status": "captured",
                        "method": "upi",
                    }
                }
            },
        }

        first = self._post_webhook(payload)
        assert first.status_code == 200
        assert first.json()["success"] is True

        booking = ConsultationBooking.objects.get(pk=data["id"])
        assert booking.status == ConsultationBooking.Status.CONFIRMED

        second = self._post_webhook(payload)
        assert second.status_code == 200
        assert PaymentWebhookEvent.objects.count() == 1
        assert Commission.objects.count() == 1

    def test_invalid_webhook_signature_is_rejected(self):
        self.make_booking()
        payload = {"event": "payment.captured", "payload": {}}
        response = self._post_webhook(payload, secret="wrong")
        assert response.status_code == 400
        assert PaymentWebhookEvent.objects.count() == 0

    def test_failed_payment_webhook_marks_payment_failed(self):
        data = self.make_booking()
        response = self._post_webhook(
            {
                "event": "payment.failed",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_failed_1",
                            "order_id": "order_test_1",
                            "amount": 110000,
                            "error_code": "BAD_REQUEST_ERROR",
                            "error_description": "Card declined",
                        }
                    }
                },
            },
            event_id="evt_failed_1",
        )
        assert response.status_code == 200
        payment = Payment.objects.get(pk=data["payment"]["id"])
        assert payment.status == Payment.Status.FAILED
        assert payment.failure_code == "BAD_REQUEST_ERROR"


class RefundTests(PaymentBase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password=PASSWORD,
            full_name="Admin",
            role=User.Role.SUPER_ADMIN,
            is_email_verified=True,
        )
        category = Category.objects.create(name="Rudraksha", slug="rudraksha")
        self.product = Product.objects.create(
            category=category,
            name="5 Mukhi Rudraksha Mala",
            slug="5-mukhi-rudraksha-mala",
            sku="RUD-5M-108",
            price="1000.00",
            stock_quantity=10,
        )
        self.order = Order.objects.create(
            order_number="UJ-2026-900001",
            customer=self.customer,
            contact_email="asha@example.com",
            contact_phone="+919876543210",
            status=Order.Status.CONFIRMED,
            payment_status=Order.PaymentStatus.PAID,
            subtotal="1000.00",
            platform_fee_total="100.00",
            grand_total="1100.00",
            shipping_address_snapshot={"recipient_name": "Asha"},
            placed_at=timezone.now(),
        )
        self.item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.product.sku,
            product_slug_snapshot=self.product.slug,
            unit_price_snapshot="1000.00",
            quantity=1,
            line_total="1000.00",
            platform_fee_snapshot="100.00",
        )
        self.commission = Commission.objects.create(
            source_type=Commission.Source.ORDER_ITEM,
            order_item=self.item,
            astrologer_price="1000.00",
            platform_fee="100.00",
            total_charged="1100.00",
            status=Commission.Status.PENDING,
        )
        self.payment = Payment.objects.create(
            payment_number="PAY-2026-900001",
            user=self.customer,
            purpose=Payment.Purpose.ORDER,
            order=self.order,
            amount="1100.00",
            status=Payment.Status.PAID,
            gateway_payment_id="pay_order_1",
        )

    def _refund(self, amount, **extra):
        self.client.force_authenticate(self.admin)
        return self.client.post(
            "/api/v1/admin/refunds/",
            {
                "payment_id": str(self.payment.id),
                "amount": amount,
                "reason": "Item arrived damaged",
                **extra,
            },
            format="json",
        )

    @override_settings(**RZP)
    def test_partial_then_full_refund_moves_the_ledger(self):
        with patch(
            "apps.payments.gateway.create_refund",
            return_value={"id": "rfnd_1", "status": "processed", "amount": 50000},
        ):
            first = self._refund("500.00")
        assert first.status_code == 201, first.json()
        assert first.json()["data"]["status"] == "PROCESSED"
        assert first.json()["data"]["method"] == "RAZORPAY"

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.commission.refresh_from_db()
        assert self.payment.status == Payment.Status.PARTIALLY_REFUNDED
        assert self.order.payment_status == Order.PaymentStatus.PARTIALLY_REFUNDED
        assert self.order.status == Order.Status.CONFIRMED
        assert self.commission.status == Commission.Status.PENDING

        with patch(
            "apps.payments.gateway.create_refund",
            return_value={"id": "rfnd_2", "status": "processed", "amount": 60000},
        ):
            second = self._refund("600.00")
        assert second.status_code == 201, second.json()

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.commission.refresh_from_db()
        assert self.payment.status == Payment.Status.REFUNDED
        assert self.order.payment_status == Order.PaymentStatus.REFUNDED
        assert self.order.status == Order.Status.REFUNDED
        assert self.commission.status == Commission.Status.REVERSED
        assert self.order.history.filter(to_status=Order.Status.REFUNDED).exists()
        assert Refund.objects.count() == 2

    @override_settings(**RZP)
    def test_refund_cannot_exceed_the_balance(self):
        with patch("apps.payments.gateway.create_refund") as gateway_call:
            response = self._refund("1200.00")
        assert response.status_code == 400
        assert response.json()["code"] == "VALIDATION_ERROR"
        gateway_call.assert_not_called()
        assert Refund.objects.count() == 0

    def test_manual_refund_works_without_gateway_keys(self):
        response = self._refund("1100.00", manual=True)
        assert response.status_code == 201, response.json()
        assert response.json()["data"]["method"] == "MANUAL"
        self.payment.refresh_from_db()
        assert self.payment.status == Payment.Status.REFUNDED

    def test_online_refund_needs_gateway_configuration(self):
        response = self._refund("100.00")
        assert response.status_code == 503
        assert response.json()["code"] == "PAYMENT_NOT_CONFIGURED"

    def test_unpaid_payment_cannot_be_refunded(self):
        self.payment.status = Payment.Status.PENDING
        self.payment.save(update_fields=["status"])
        with self.assertRaises(Exception) as raised:
            create_refund(self.payment, amount="100.00", reason="x", manual=True)
        assert "PAYMENT_NOT_REFUNDABLE" in str(getattr(raised.exception, "code", ""))

    def test_customer_cannot_list_or_create_refunds(self):
        self.client.force_authenticate(self.customer)
        listed = self.client.get("/api/v1/admin/refunds/")
        assert listed.status_code == 403
        created = self.client.post(
            "/api/v1/admin/refunds/",
            {"payment_id": str(self.payment.id), "reason": "x", "manual": True},
            format="json",
        )
        assert created.status_code == 403

    def test_reconciliation_reports_captured_refunded_and_issues(self):
        Refund.objects.create(
            refund_number="REF-2026-000001",
            payment=self.payment,
            order=self.order,
            amount="100.00",
            status=Refund.Status.PROCESSED,
            method=Refund.Method.MANUAL,
            processed_at=timezone.now(),
        )
        self.order.status = Order.Status.PENDING_PAYMENT
        self.order.save(update_fields=["status"])

        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/admin/refunds/reconciliation/")
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["payments"]["captured_total"] == "1100.00"
        assert data["payments"]["refunded_total"] == "100.00"
        assert data["payments"]["net_total"] == "1000.00"
        assert data["issues"]["paid_order_not_confirmed"]["count"] == 1

        self.client.force_authenticate(self.customer)
        assert self.client.get(
            "/api/v1/admin/refunds/reconciliation/"
        ).status_code == 403

    def test_report_function_is_available_without_http(self):
        report = reconciliation_report()
        assert report["payments"]["total"] == 1
        assert "gateway_configured" in report


class PaymentPermissionTests(PaymentBase):
    def test_astrologer_payment_list_is_read_only_status(self):
        self.make_booking()
        astrologer_user = self.astrologer.user
        self.client.force_authenticate(astrologer_user)
        response = self.client.get("/api/v1/payments/")
        assert response.status_code == 200
        row = response.json()["data"][0]
        assert "gateway_signature" not in row
        assert "raw_response" not in row

    def test_customer_only_sees_own_payments(self):
        self.make_booking()
        other = User.objects.create_user(
            email="bob@example.com",
            password=PASSWORD,
            full_name="Bob",
            is_email_verified=True,
        )
        self.client.force_authenticate(other)
        response = self.client.get("/api/v1/payments/")
        assert response.json()["meta"]["total_items"] == 0
