from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import AuditLog

PASSWORD = "Saffron!2345"


class AuditLogTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@example.com", password=PASSWORD, full_name="Admin"
        )

    def test_admin_creating_astrologer_writes_audit_entry(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            "/api/v1/admin/astrologers/",
            {
                "full_name": "Pandit Ji",
                "email": "pandit@example.com",
                "phone": "+919812345678",
            },
            format="json",
        )
        assert response.status_code == 201, response.json()

        astrologer = User.objects.get(email="pandit@example.com")
        assert astrologer.role == User.Role.ASTROLOGER
        assert astrologer.has_usable_password() is False

        entry = AuditLog.objects.get(action="astrologer.create")
        assert entry.actor == self.admin
        assert entry.actor_role == "SUPER_ADMIN"
        assert entry.entity_id == str(astrologer.id)
        assert entry.after["email"] == "pandit@example.com"
        assert entry.request_id

    def test_customer_cannot_create_astrologer(self):
        customer = User.objects.create_user(
            email="customer@example.com", password=PASSWORD, full_name="Customer"
        )
        self.client.force_authenticate(customer)
        response = self.client.post(
            "/api/v1/admin/astrologers/",
            {"full_name": "X", "email": "x@example.com"},
            format="json",
        )
        assert response.status_code == 403
        assert response.json()["code"] == "PERMISSION_DENIED"

    def test_suspend_and_activate_are_audited(self):
        target = User.objects.create_user(
            email="astro@example.com",
            password=PASSWORD,
            full_name="Astro",
            role=User.Role.ASTROLOGER,
        )
        self.client.force_authenticate(self.admin)

        suspend = self.client.post(f"/api/v1/admin/astrologers/{target.id}/suspend/")
        assert suspend.status_code == 200, suspend.json()
        target.refresh_from_db()
        assert target.is_active is False
        assert AuditLog.objects.filter(action="user.suspend").exists()

        activate = self.client.post(f"/api/v1/admin/astrologers/{target.id}/activate/")
        assert activate.status_code == 200
        target.refresh_from_db()
        assert target.is_active is True
        assert AuditLog.objects.filter(action="user.activate").exists()
