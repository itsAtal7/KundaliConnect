"""Mandated permission cases 1, 2 and 8 (PERMISSIONS.md §9)."""
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog

from .base import make_astrologer, make_product, make_user


class ProductPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astro_a = make_astrologer("a@example.com", "Pandit A")
        self.astro_b = make_astrologer("b@example.com", "Pandit B")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.product = make_product(self.astro_b.user, name="B Mala", sku="B-1")

    def test_case_1_astrologer_edits_another_astrologers_product(self):
        self.client.force_authenticate(self.astro_a.user)
        response = self.client.patch(
            f"/api/v1/products/{self.product.slug}/",
            {"price": "1200.00"},
            format="json",
        )
        assert response.status_code == 200, response.json()

        self.product.refresh_from_db()
        assert self.product.price == Decimal("1200.00")
        assert self.product.updated_by_id == self.astro_a.user_id
        assert AuditLog.objects.filter(
            action="product.update",
            entity_id=str(self.product.id),
            actor=self.astro_a.user,
        ).exists()

    def test_case_2_astrologer_deletes_another_astrologers_product(self):
        self.client.force_authenticate(self.astro_a.user)
        response = self.client.delete(f"/api/v1/products/{self.product.slug}/")
        assert response.status_code == 204

        self.product.refresh_from_db()
        assert self.product.deleted_at is not None
        assert self.product.is_active is False
        assert AuditLog.objects.filter(
            action="product.delete", entity_id=str(self.product.id)
        ).exists()

    def test_case_8_customer_cannot_create_update_or_delete_products(self):
        self.client.force_authenticate(self.customer)
        created = self.client.post(
            "/api/v1/products/",
            {
                "category": str(self.product.category_id),
                "name": "Saffron Mala",
                "sku": "CUST-1",
                "price": "500.00",
            },
            format="json",
        )
        assert created.status_code == 403

        patched = self.client.patch(
            f"/api/v1/products/{self.product.slug}/",
            {"price": "1.00"},
            format="json",
        )
        assert patched.status_code == 403

        deleted = self.client.delete(f"/api/v1/products/{self.product.slug}/")
        assert deleted.status_code == 403

        self.product.refresh_from_db()
        assert self.product.deleted_at is None
        assert self.product.price == Decimal("1000.00")
