"""Admin portal APIs: user directory, astrologer directory and platform settings."""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.content.models import PlatformSetting

from .base import make_astrologer, make_user


class AdminPortalTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user("admin@example.com", "SUPER_ADMIN", "Admin")
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.astrologer = make_astrologer("pandit@example.com")

    def test_admin_lists_all_users_and_filters_customers(self):
        self.client.force_authenticate(self.admin)
        all_users = self.client.get("/api/v1/admin/users/")
        assert all_users.status_code == 200, all_users.json()
        assert {row["role"] for row in all_users.json()["data"]} == {
            "SUPER_ADMIN",
            "CUSTOMER",
            "ASTROLOGER",
        }

        customers = self.client.get("/api/v1/admin/users/?role=CUSTOMER")
        assert customers.status_code == 200
        assert [row["email"] for row in customers.json()["data"]] == ["asha@example.com"]

    def test_non_admins_cannot_use_admin_portal_apis(self):
        for user in (self.customer, self.astrologer):
            self.client.force_authenticate(user)
            for path in (
                "/api/v1/admin/users/",
                "/api/v1/admin/astrologer-profiles/",
                "/api/v1/settings/admin/",
            ):
                response = self.client.get(path)
                assert response.status_code == 403, (path, response.status_code)

    def test_suspend_and_activate_are_audited(self):
        self.client.force_authenticate(self.admin)
        suspended = self.client.post(f"/api/v1/admin/users/{self.customer.id}/suspend/")
        assert suspended.status_code == 200, suspended.json()
        self.customer.refresh_from_db()
        assert self.customer.is_active is False
        assert AuditLog.objects.filter(action="user.suspend", actor=self.admin).exists()

        activated = self.client.post(f"/api/v1/admin/users/{self.customer.id}/activate/")
        assert activated.status_code == 200
        self.customer.refresh_from_db()
        assert self.customer.is_active is True

    def test_admin_cannot_suspend_self(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(f"/api/v1/admin/users/{self.admin.id}/suspend/")
        assert response.status_code == 400
        self.admin.refresh_from_db()
        assert self.admin.is_active is True

    def test_admin_creates_astrologer_user_with_profile(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            "/api/v1/admin/users/",
            {
                "full_name": "Pandit New",
                "email": "new.astrologer@example.com",
                "role": "ASTROLOGER",
                "password": "strong-pass-12345",
            },
            format="json",
        )
        assert response.status_code == 201, response.json()
        assert response.json()["data"]["role"] == "ASTROLOGER"

        from apps.astrologers.models import AstrologerProfile

        profile = AstrologerProfile.objects.get(user__email="new.astrologer@example.com")
        assert profile.display_name == "Pandit New"
        assert profile.verification_status == AstrologerProfile.Verification.PENDING

    def test_astrologer_directory_lists_and_verifies_profiles(self):
        profile = self.astrologer
        profile.verification_status = profile.Verification.PENDING
        profile.save(update_fields=["verification_status"])

        self.client.force_authenticate(self.admin)
        listed = self.client.get("/api/v1/admin/astrologer-profiles/")
        assert listed.status_code == 200, listed.json()
        assert [row["email"] for row in listed.json()["data"]] == ["pandit@example.com"]

        verified = self.client.post(
            f"/api/v1/admin/astrologer-profiles/{profile.id}/verify/"
        )
        assert verified.status_code == 200, verified.json()
        profile.refresh_from_db()
        assert profile.verification_status == profile.Verification.VERIFIED

    def test_admin_can_read_and_update_platform_settings(self):
        self.client.force_authenticate(self.admin)
        read = self.client.get("/api/v1/settings/admin/")
        assert read.status_code == 200, read.json()

        updated = self.client.patch(
            "/api/v1/settings/admin/",
            {"site_name": "Ujjain Astro", "booking_hold_minutes": 20},
            format="json",
        )
        assert updated.status_code == 200, updated.json()
        row = PlatformSetting.load()
        assert row.site_name == "Ujjain Astro"
        assert row.booking_hold_minutes == 20
        assert AuditLog.objects.filter(action="settings.update", actor=self.admin).exists()
