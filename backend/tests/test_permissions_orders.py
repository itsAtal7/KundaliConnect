"""Mandated permission case 3: shared order visibility (PERMISSIONS.md §9)."""
from django.test import TestCase
from rest_framework.test import APIClient

from .base import make_astrologer, make_order, make_product, make_user


class OrderPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astro_a = make_astrologer("a@example.com", "Pandit A")
        self.astro_b = make_astrologer("b@example.com", "Pandit B")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.product = make_product(self.astro_b.user, name="B Mala", sku="B-1")
        self.order = make_order(self.customer, self.product)

    def test_case_3_astrologer_views_all_product_orders(self):
        self.client.force_authenticate(self.astro_a.user)
        listed = self.client.get("/api/v1/orders/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 1

        staff_list = self.client.get("/api/v1/admin/orders/")
        assert staff_list.status_code == 200
        assert staff_list.json()["meta"]["total_items"] == 1

        detail = self.client.get(f"/api/v1/orders/{self.order.order_number}/")
        assert detail.status_code == 200
        assert detail.json()["data"]["items"][0]["sku_snapshot"] == "B-1"

    def test_customer_sees_only_their_own_orders(self):
        stranger = make_user("bob@example.com", name="Bob")
        self.client.force_authenticate(stranger)
        listed = self.client.get("/api/v1/orders/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 0

    def test_anonymous_cannot_list_orders(self):
        assert self.client.get("/api/v1/orders/").status_code == 401
