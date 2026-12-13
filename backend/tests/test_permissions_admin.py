"""Mandated permission case 10: Super Admin operations (PERMISSIONS.md §9)."""
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.payments.models import Refund

from .base import make_order, make_payment, make_product, make_user


class AdminPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user("admin@example.com", "SUPER_ADMIN", "Admin")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.product = make_product(self.admin)
        self.order = make_order(self.customer, self.product)
        self.payment = make_payment(self.customer, self.order)

    def test_case_10_admin_operations_succeed_and_are_audited(self):
        self.client.force_authenticate(self.admin)

        updated = self.client.patch(
            f"/api/v1/products/{self.product.slug}/",
            {"price": "1250.00"},
            format="json",
        )
        assert updated.status_code == 200, updated.json()
        assert AuditLog.objects.filter(
            action="product.update", actor=self.admin
        ).exists()

        refund = self.client.post(
            "/api/v1/admin/refunds/",
            {
                "payment_id": str(self.payment.id),
                "amount": "100.00",
                "reason": "Partial goodwill refund",
                "manual": True,
            },
            format="json",
        )
        assert refund.status_code == 201, refund.json()
        assert Refund.objects.filter(payment=self.payment).count() == 1
        assert AuditLog.objects.filter(
            action="payment.refund", actor=self.admin
        ).exists()

        self.product.refresh_from_db()
        assert self.product.price == Decimal("1250.00")

    def test_admin_sees_all_orders(self):
        self.client.force_authenticate(self.admin)
        listed = self.client.get("/api/v1/admin/orders/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 1
