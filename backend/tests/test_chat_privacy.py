"""Mandated permission cases 6 and 13: chat privacy (OD-03)."""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.chat.services import conversation_for_booking

from .base import make_astrologer, make_booking, make_user


class ChatPrivacyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.other_astrologer = make_astrologer("shyam@example.com", "Pandit Shyam")
        self.admin = make_user("admin@example.com", "SUPER_ADMIN", "Admin")
        self.booking = make_booking(self.customer, self.astrologer)
        self.conversation = conversation_for_booking(self.booking)

    def test_case_6_other_astrologer_is_refused_on_every_chat_route(self):
        self.client.force_authenticate(self.other_astrologer.user)
        base = f"/api/v1/conversations/{self.conversation.id}"

        listed = self.client.get("/api/v1/conversations/")
        assert listed.status_code == 200
        assert listed.json()["meta"]["total_items"] == 0

        for path in (base + "/", base + "/messages/"):
            assert self.client.get(path).status_code == 404, path

        assert self.client.post(
            base + "/messages/", {"body": "let me in"}, format="json"
        ).status_code == 404
        assert self.client.post(base + "/read/", {}, format="json").status_code == 404
        assert self.client.post(
            "/api/v1/chat/ws-ticket/",
            {"conversation_id": str(self.conversation.id)},
            format="json",
        ).status_code == 404

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        upload = SimpleUploadedFile(
            "intrusion.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"
        )
        with self.settings(CHAT_MEDIA_ROOT=media_root):
            attached = self.client.post(
                base + "/attachments/", {"file": upload}, format="multipart"
            )
        assert attached.status_code == 404

    def test_case_13_super_admin_has_no_chat_read_path(self):
        self.client.force_authenticate(self.admin)
        base = f"/api/v1/conversations/{self.conversation.id}"
        for path in (
            "/api/v1/admin/conversations/",
            "/api/v1/admin/messages/",
            base + "/",
            base + "/messages/",
        ):
            assert self.client.get(path).status_code in {403, 404}, path

        assert self.client.post(
            "/api/v1/chat/ws-ticket/",
            {"conversation_id": str(self.conversation.id)},
            format="json",
        ).status_code == 404
