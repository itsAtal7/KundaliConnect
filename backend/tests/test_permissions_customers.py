"""Mandated permission case 5: customer isolation (PERMISSIONS.md §9)."""
from django.test import TestCase
from rest_framework.test import APIClient

from .base import (
    make_booking,
    make_astrologer,
    make_order,
    make_payment,
    make_product,
    make_user,
)


class CustomerIsolationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.customer_a = make_user("asha@example.com", name="Asha Verma")
        self.customer_b = make_user("bob@example.com", name="Bob")
        self.product = make_product(self.astrologer.user)
        self.order = make_order(self.customer_b, self.product)
        self.payment = make_payment(self.customer_b, self.order)
        self.booking = make_booking(self.customer_b, self.astrologer)

    def test_case_5_customer_cannot_read_another_customers_records(self):
        self.client.force_authenticate(self.customer_a)
        for path in (
            f"/api/v1/orders/{self.order.order_number}/",
            f"/api/v1/payments/{self.payment.id}/",
            f"/api/v1/bookings/{self.booking.id}/",
        ):
            assert self.client.get(path).status_code == 404, path

        orders = self.client.get("/api/v1/orders/")
        assert orders.json()["meta"]["total_items"] == 0

        notifications = self.client.get("/api/v1/notifications/")
        assert notifications.status_code == 200
        assert notifications.json()["meta"]["total_items"] == 0

    def test_anonymous_cannot_read_customer_records(self):
        for path in (
            "/api/v1/orders/",
            f"/api/v1/orders/{self.order.order_number}/",
            "/api/v1/bookings/",
            "/api/v1/notifications/",
        ):
            assert self.client.get(path).status_code == 401, path
