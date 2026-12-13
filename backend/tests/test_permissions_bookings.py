"""Mandated permission case 4: shared booking visibility (PERMISSIONS.md §9)."""
from django.test import TestCase
from rest_framework.test import APIClient

from .base import make_astrologer, make_booking, make_user


class BookingPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astro_a = make_astrologer("a@example.com", "Pandit A")
        self.astro_b = make_astrologer("b@example.com", "Pandit B")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.booking = make_booking(self.customer, self.astro_b)

    def test_case_4_astrologer_views_all_consultation_bookings(self):
        self.client.force_authenticate(self.astro_a.user)
        listed = self.client.get("/api/v1/bookings/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 1

        detail = self.client.get(f"/api/v1/bookings/{self.booking.id}/")
        assert detail.status_code == 200
        assert detail.json()["data"]["booking_number"] == self.booking.booking_number

    def test_astrologer_cannot_read_unassigned_kundali_details(self):
        self.client.force_authenticate(self.astro_a.user)
        detail = self.client.get(f"/api/v1/bookings/{self.booking.id}/")
        assert detail.status_code == 200
        assert detail.json()["data"].get("kundali_details") in (None, {})

    def test_customer_sees_only_their_own_bookings(self):
        stranger = make_user("bob@example.com", name="Bob")
        self.client.force_authenticate(stranger)
        listed = self.client.get("/api/v1/bookings/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 0
