"""Mandated permission case 9: astrologers cannot touch money (PERMISSIONS.md §9)."""
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.payments.models import Refund

from .base import make_astrologer, make_order, make_payment, make_product, make_user


class PaymentPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.product = make_product(self.astrologer.user)
        self.order = make_order(self.customer, self.product)
        self.payment = make_payment(self.customer, self.order)

    def test_case_9_astrologer_cannot_modify_payment_or_refund(self):
        self.client.force_authenticate(self.astrologer.user)

        assert self.client.patch(
            f"/api/v1/payments/{self.payment.id}/",
            {"amount": "1.00"},
            format="json",
        ).status_code == 405
        assert self.client.delete(f"/api/v1/payments/{self.payment.id}/").status_code == 405

        refund = self.client.post(
            "/api/v1/admin/refunds/",
            {
                "payment_id": str(self.payment.id),
                "reason": "Astrologer attempts a refund",
                "manual": True,
            },
            format="json",
        )
        assert refund.status_code == 403
        assert Refund.objects.count() == 0

        assert self.client.get(
            "/api/v1/admin/refunds/reconciliation/"
        ).status_code == 403

        self.payment.refresh_from_db()
        assert self.payment.amount == Decimal("1100.00")
