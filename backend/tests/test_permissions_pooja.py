"""Mandated permission cases 11 and 12: shared pooja management (OD-01)."""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.pooja.models import PoojaBooking, PoojaService

from .base import (
    make_astrologer,
    make_pooja_booking,
    make_pooja_service,
    make_user,
)


class PoojaPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astro_a = make_astrologer("a@example.com", "Pandit A")
        self.astro_b = make_astrologer("b@example.com", "Pandit B")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.service = make_pooja_service(self.astro_b.user, name="Graha Shanti")

    def test_case_11_astrologer_edits_and_deletes_another_astrologers_service(self):
        self.client.force_authenticate(self.astro_a.user)
        updated = self.client.patch(
            f"/api/v1/pooja-services/{self.service.slug}/",
            {"price": "2400.00"},
            format="json",
        )
        assert updated.status_code == 200, updated.json()
        assert AuditLog.objects.filter(
            action="pooja_service.update",
            entity_id=str(self.service.id),
            actor=self.astro_a.user,
        ).exists()

        deleted = self.client.delete(f"/api/v1/pooja-services/{self.service.slug}/")
        assert deleted.status_code == 204
        assert PoojaService.objects.get(pk=self.service.pk).deleted_at is not None
        assert AuditLog.objects.filter(
            action="pooja_service.delete", entity_id=str(self.service.id)
        ).exists()

    def test_case_12_astrologer_updates_another_astrologers_pooja_booking(self):
        booking = make_pooja_booking(self.customer, self.service)
        self.client.force_authenticate(self.astro_a.user)
        response = self.client.post(
            f"/api/v1/pooja-bookings/{booking.id}/status/",
            {"status": "CANCELLED", "note": "Shared ops update"},
            format="json",
        )
        assert response.status_code == 200, response.json()

        booking.refresh_from_db()
        assert booking.status == PoojaBooking.Status.CANCELLED
        assert AuditLog.objects.filter(
            action="pooja.status_change",
            entity_id=str(booking.id),
            actor=self.astro_a.user,
        ).exists()
