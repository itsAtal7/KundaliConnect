from types import SimpleNamespace

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User

from . import encryption
from .permissions import (
    IsAstrologerOrAdmin,
    IsOwnerOrAdmin,
    IsSuperAdmin,
    IsVerifiedCustomer,
    ReadOnlyOrAstrologerOrAdmin,
)

PASSWORD = "Saffron!2345"


def fake_request(user):
    return SimpleNamespace(user=user, method="GET")


def fake_view(**attrs):
    return SimpleNamespace(**attrs)


class PermissionClassTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@example.com", password=PASSWORD, full_name="Admin"
        )
        self.astrologer = User.objects.create_user(
            email="astro@example.com",
            password=PASSWORD,
            full_name="Astro",
            role=User.Role.ASTROLOGER,
        )
        self.customer = User.objects.create_user(
            email="cust@example.com", password=PASSWORD, full_name="Cust"
        )

    def test_role_gates(self):
        assert IsSuperAdmin().has_permission(fake_request(self.admin), fake_view())
        assert not IsSuperAdmin().has_permission(fake_request(self.astrologer), fake_view())
        assert IsAstrologerOrAdmin().has_permission(
            fake_request(self.astrologer), fake_view()
        )
        assert not IsAstrologerOrAdmin().has_permission(
            fake_request(self.customer), fake_view()
        )

    def test_read_only_open_writes_restricted(self):
        permission = ReadOnlyOrAstrologerOrAdmin()
        assert permission.has_permission(fake_request(self.customer), fake_view())
        post = SimpleNamespace(user=self.customer, method="POST")
        assert not permission.has_permission(post, fake_view())

    def test_owner_scope_hides_other_customers_records(self):
        permission = IsOwnerOrAdmin()
        other = SimpleNamespace(id="other-id")
        record = SimpleNamespace(user=self.customer)
        assert permission.has_object_permission(
            fake_request(self.customer), fake_view(owner_field="user"), record
        )
        assert not permission.has_object_permission(
            fake_request(self.astrologer), fake_view(owner_field="user"), record
        )
        assert permission.has_object_permission(
            fake_request(self.admin), fake_view(owner_field="user"), record
        )
        assert not permission.has_object_permission(
            fake_request(other), fake_view(owner_field="user"), record
        )

    def test_verified_customer_requires_email_verification(self):
        permission = IsVerifiedCustomer()
        assert not permission.has_permission(fake_request(self.customer), fake_view())
        self.customer.is_email_verified = True
        self.customer.save()
        assert permission.has_permission(fake_request(self.customer), fake_view())


class EncryptionTests(TestCase):
    def test_round_trip(self):
        token = encryption.encrypt("born 06:45 in Ujjain")
        assert token != "born 06:45 in Ujjain"
        assert encryption.decrypt(token) == "born 06:45 in Ujjain"

    def test_tampered_token_rejected(self):
        with self.assertRaises(ValueError):
            encryption.decrypt("not-a-valid-token")


class ErrorEnvelopeTests(TestCase):
    def test_404_is_enveloped_with_request_id(self):
        response = APIClient().get("/api/v1/products/unknown/")
        body = response.json()
        assert response.status_code == 404
        assert body["success"] is False
        assert body["code"] == "NOT_FOUND"
        assert body["request_id"]
        assert response["X-Request-ID"] == body["request_id"]


class HealthTests(TestCase):
    def test_probes(self):
        client = APIClient()
        assert client.get("/healthz").status_code == 200
        assert client.get("/readyz").status_code == 200
