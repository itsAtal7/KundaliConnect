import re
import shutil
import tempfile
from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from .models import User

PASSWORD = "Saffron!2345"


def token_from_email(body: str) -> str:
    match = re.search(r"https?://\S+", body)
    assert match, "email has no link"
    return parse_qs(urlparse(match.group(0)).query)["token"][0]


class AuthFlowTests(APITestCase):
    def register(self, email="asha@example.com", password=PASSWORD):
        return self.client.post(
            "/api/v1/auth/register/",
            {
                "full_name": "Asha Verma",
                "email": email,
                "password": password,
                "phone": "+919876543210",
            },
            format="json",
        )

    def login(self, email="asha@example.com", password=PASSWORD):
        return self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
        )

    def test_register_returns_envelope_and_sends_verification(self):
        response = self.register()
        assert response.status_code == 201, response.json()
        body = response.json()
        assert body["success"] is True
        assert body["data"]["role"] == "CUSTOMER"
        assert body["data"]["is_email_verified"] is False

        user = User.objects.get(email="asha@example.com")
        assert user.check_password(PASSWORD)
        assert len(mail.outbox) == 1
        assert "verify" in mail.outbox[0].body.lower()

    def test_verify_login_refresh_me_logout(self):
        self.register()
        token = token_from_email(mail.outbox[0].body)

        verify = self.client.post(
            "/api/v1/auth/verify-email/", {"token": token}, format="json"
        )
        assert verify.status_code == 200, verify.json()
        assert User.objects.get(email="asha@example.com").is_email_verified is True

        login = self.login()
        assert login.status_code == 200, login.json()
        access = login.json()["data"]["access"]
        assert login.json()["data"]["expires_in"] > 0
        assert "refresh_token" in login.cookies
        assert login.cookies["refresh_token"]["httponly"] is True

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me = self.client.get("/api/v1/auth/me/")
        assert me.status_code == 200
        assert me.json()["data"]["email"] == "asha@example.com"

        patch = self.client.patch(
            "/api/v1/auth/me/", {"full_name": "Asha V."}, format="json"
        )
        assert patch.status_code == 200
        assert patch.json()["data"]["full_name"] == "Asha V."

        self.client.credentials()
        refresh = self.client.post("/api/v1/auth/refresh/")
        assert refresh.status_code == 200, refresh.json()
        access = refresh.json()["data"]["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout = self.client.post("/api/v1/auth/logout/")
        self.client.credentials()
        assert logout.status_code == 204

        denied = self.client.post("/api/v1/auth/refresh/")
        assert denied.status_code == 401
        assert denied.json()["code"] == "AUTH_REQUIRED"

    def test_duplicate_registration_rejected(self):
        self.register()
        response = self.register()
        assert response.status_code == 400
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert "email" in body["errors"]

    def test_invalid_credentials_are_indistinguishable(self):
        self.register()
        wrong_password = self.login(password="WrongPass!234")
        unknown_email = self.login(email="nobody@example.com")
        assert wrong_password.status_code == 401
        assert unknown_email.status_code == 401
        assert (
            wrong_password.json()["message"] == unknown_email.json()["message"]
        )

    def test_suspended_account_cannot_log_in(self):
        self.register()
        User.objects.filter(email="asha@example.com").update(is_active=False)
        response = self.login()
        assert response.status_code == 403
        assert response.json()["code"] == "ACCOUNT_SUSPENDED"

    def test_password_reset_flow(self):
        self.register()
        mail.outbox.clear()

        request = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "asha@example.com"},
            format="json",
        )
        assert request.status_code == 200
        assert len(mail.outbox) == 1
        token = token_from_email(mail.outbox[0].body)

        confirm = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {"token": token, "new_password": "NewSaffron!2345"},
            format="json",
        )
        assert confirm.status_code == 200, confirm.json()

        assert self.login(password="NewSaffron!2345").status_code == 200
        assert self.login().status_code == 401

        reused = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {"token": token, "new_password": "Another!2345"},
            format="json",
        )
        assert reused.status_code == 400
        assert reused.json()["code"] == "INVALID_TOKEN"

    def test_anonymous_cannot_read_me(self):
        response = self.client.get("/api/v1/auth/me/")
        assert response.status_code == 401
        assert response.json()["code"] == "AUTH_REQUIRED"
        assert response.json()["request_id"]


class AvatarTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="photo@example.com", password=PASSWORD, full_name="Photo User"
        )
        self.client.force_authenticate(self.user)
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, True)

    def _png(self):
        return SimpleUploadedFile(
            "me.png", b"\x89PNG\r\n\x1a\n" + b"0" * 24, content_type="image/png"
        )

    def test_upload_shows_in_me_and_remove_clears_it(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self.client.post(
                "/api/v1/auth/avatar/", {"avatar": self._png()}, format="multipart"
            )
            assert response.status_code == 200, response.json()
            url = response.json()["data"]["avatar_url"]
            assert url.startswith("/media/avatars/")

            me = self.client.get("/api/v1/auth/me/")
            assert me.json()["data"]["avatar_url"] == url

            removed = self.client.delete("/api/v1/auth/avatar/")
            assert removed.status_code == 204
            self.user.refresh_from_db()
            assert self.user.avatar == ""

    def test_rejects_a_file_that_is_not_an_image(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            upload = SimpleUploadedFile(
                "me.png", b"not an image", content_type="image/png"
            )
            response = self.client.post(
                "/api/v1/auth/avatar/", {"avatar": upload}, format="multipart"
            )
            assert response.status_code == 400
            assert "avatar" in response.json()["errors"]


class AdminAccessTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@example.com", password=PASSWORD, full_name="Admin"
        )
        self.customer = User.objects.create_user(
            email="customer@example.com", password=PASSWORD, full_name="Customer"
        )

    def test_customer_cannot_list_audit_logs(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/v1/admin/audit-logs/")
        assert response.status_code == 403
        assert response.json()["code"] == "PERMISSION_DENIED"

    def test_admin_can_list_audit_logs(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/admin/audit-logs/")
        assert response.status_code == 200
        assert response.json()["success"] is True
