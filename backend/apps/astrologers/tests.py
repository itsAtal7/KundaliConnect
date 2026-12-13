from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.consultations.models import ConsultationCategory, ConsultationService

from .models import AstrologerAvailability, AstrologerProfile

PASSWORD = "Saffron!2345"


def make_astrologer(email="astro@example.com", name="Pandit Ravi", verified=True):
    user = User.objects.create_user(
        email=email, password=PASSWORD, full_name=name, role=User.Role.ASTROLOGER
    )
    return AstrologerProfile.objects.create(
        user=user,
        display_name=name,
        verification_status=(
            AstrologerProfile.Verification.VERIFIED
            if verified
            else AstrologerProfile.Verification.PENDING
        ),
        languages=["en", "hi"],
        consultation_modes=["VIDEO", "REPORT"],
    )


class AstrologerDirectoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.verified = make_astrologer()
        self.pending = make_astrologer("pending@example.com", "Pending Astro", verified=False)
        self.category = ConsultationCategory.objects.create(
            name="Career", slug="career", sort_order=1
        )
        self.service = ConsultationService.objects.create(
            astrologer=self.verified,
            category=self.category,
            title="45-min Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
        )

    def test_directory_only_lists_verified_active_astrologers(self):
        response = self.client.get("/api/v1/astrologers/")
        assert response.status_code == 200
        body = response.json()
        slugs = {item["slug"] for item in body["data"]}
        assert slugs == {self.verified.slug}

    def test_detail_includes_services_and_category(self):
        response = self.client.get(f"/api/v1/astrologers/{self.verified.slug}/")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["services"][0]["title"] == "45-min Career Reading"
        assert data["min_price"] == "1000.00"
        assert data["categories"][0]["slug"] == "career"

    def test_pending_astrologer_detail_is_hidden(self):
        response = self.client.get(f"/api/v1/astrologers/{self.pending.slug}/")
        assert response.status_code == 404

    def test_filter_by_mode_and_category(self):
        response = self.client.get("/api/v1/astrologers/?mode=VIDEO&category=career")
        assert response.status_code == 200, response.json()
        assert response.json()["meta"]["total_items"] == 1

    def test_slots_endpoint_requires_service_and_date(self):
        response = self.client.get(f"/api/v1/astrologers/{self.verified.slug}/slots/")
        assert response.status_code == 400
        assert response.json()["code"] == "VALIDATION_ERROR"

    def test_slots_endpoint_returns_available_times(self):
        target = (timezone.now() + timedelta(days=3)).date()
        AstrologerAvailability.objects.create(
            astrologer=self.verified,
            weekday=target.weekday(),
            start_time=time(9, 0),
            end_time=time(12, 0),
            slot_minutes=60,
            mode="VIDEO",
        )
        response = self.client.get(
            f"/api/v1/astrologers/{self.verified.slug}/slots/",
            {"service": str(self.service.id), "date": target.isoformat()},
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["timezone"] == "Asia/Kolkata"
        assert len(data["slots"]) >= 2
        first = data["slots"][0]
        assert first["label"]
        assert first["starts_at"].endswith("+00:00")

    def test_whole_day_exception_empties_the_day(self):
        target = (timezone.now() + timedelta(days=4)).date()
        AstrologerAvailability.objects.create(
            astrologer=self.verified,
            weekday=target.weekday(),
            start_time=time(9, 0),
            end_time=time(12, 0),
            slot_minutes=30,
            mode="VIDEO",
        )
        from .models import AstrologerException

        AstrologerException.objects.create(astrologer=self.verified, date=target)
        response = self.client.get(
            f"/api/v1/astrologers/{self.verified.slug}/slots/",
            {"service": str(self.service.id), "date": target.isoformat()},
        )
        assert response.json()["data"]["slots"] == []

    def test_timezone_math_is_ist(self):
        target = (timezone.now() + timedelta(days=5)).date()
        AstrologerAvailability.objects.create(
            astrologer=self.verified,
            weekday=target.weekday(),
            start_time=time(9, 0),
            end_time=time(10, 0),
            slot_minutes=60,
            mode="VIDEO",
        )
        response = self.client.get(
            f"/api/v1/astrologers/{self.verified.slug}/slots/",
            {"service": str(self.service.id), "date": target.isoformat()},
        )
        slot = response.json()["data"]["slots"][0]
        assert slot["label"] == "09:00"
        starts = datetime.fromisoformat(slot["starts_at"])
        assert starts.astimezone(ZoneInfo("Asia/Kolkata")).hour == 9
