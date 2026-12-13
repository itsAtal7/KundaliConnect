import os
import shutil
import tempfile
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.consultations.models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
)
from apps.notifications.models import Notification, NotificationDelivery, NotificationPreference
from apps.notifications.services import notify

from .models import Conversation, Message
from .routing import websocket_urlpatterns
from .services import (
    conversation_for_booking,
    create_ws_ticket,
    consume_ws_ticket,
    send_message,
    touch_presence,
)

PASSWORD = "Saffron!2345"


def make_user(email, role=User.Role.CUSTOMER, full_name="User"):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=full_name,
        role=role,
        is_email_verified=True,
    )


class ChatBase(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user("asha@example.com", full_name="Asha Verma")
        self.other_customer = make_user("bob@example.com", full_name="Bob")
        astro_user = make_user(
            "ravi@example.com", role=User.Role.ASTROLOGER, full_name="Pandit Ravi"
        )
        other_astro_user = make_user(
            "shyam@example.com", role=User.Role.ASTROLOGER, full_name="Pandit Shyam"
        )
        self.admin = make_user(
            "admin@example.com", role=User.Role.SUPER_ADMIN, full_name="Admin"
        )
        self.astrologer = AstrologerProfile.objects.create(
            user=astro_user,
            display_name="Pandit Ravi",
            verification_status=AstrologerProfile.Verification.VERIFIED,
        )
        self.other_astrologer = AstrologerProfile.objects.create(
            user=other_astro_user,
            display_name="Pandit Shyam",
            verification_status=AstrologerProfile.Verification.VERIFIED,
        )
        category = ConsultationCategory.objects.create(name="Career", slug="career")
        self.service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=category,
            title="45-min Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
        )
        self.booking = ConsultationBooking.objects.create(
            booking_number="CONS-2026-000123",
            customer=self.customer,
            astrologer=self.astrologer,
            service=self.service,
            category_name_snapshot="Career",
            service_title_snapshot="45-min Career Reading",
            mode="VIDEO",
            starts_at=timezone.now() + timedelta(days=2),
            ends_at=timezone.now() + timedelta(days=2, minutes=45),
            astrologer_price_snapshot="1000.00",
            platform_fee_snapshot="100.00",
            total_amount="1100.00",
            contact_name="Asha Verma",
            contact_email="asha@example.com",
            contact_whatsapp="+919876543210",
            status=ConsultationBooking.Status.CONFIRMED,
        )
        self.conversation = conversation_for_booking(self.booking)


class ConversationCreationTests(ChatBase):
    def test_booking_creates_one_private_thread_with_system_note(self):
        conversation = conversation_for_booking(self.booking)
        assert conversation.id == self.conversation.id
        assert Conversation.objects.filter(consultation_booking=self.booking).count() == 1
        assert conversation.messages.filter(message_type=Message.Type.SYSTEM).count() == 1
        assert conversation.subject.startswith("45-min Career Reading")

    def test_conversation_list_presence_adds_no_query_per_thread(self):
        self.client.force_authenticate(self.customer)
        url = "/api/v1/conversations/?page_size=50"

        with CaptureQueriesContext(connection) as single:
            assert self.client.get(url).status_code == 200

        for index in range(5):
            booking = ConsultationBooking.objects.create(
                booking_number=f"CONS-2026-0002{index:02d}",
                customer=self.customer,
                astrologer=self.astrologer,
                service=self.service,
                category_name_snapshot="Career",
                service_title_snapshot="45-min Career Reading",
                mode="VIDEO",
                starts_at=timezone.now() + timedelta(days=3 + index),
                ends_at=timezone.now() + timedelta(days=3 + index, minutes=45),
                astrologer_price_snapshot="1000.00",
                platform_fee_snapshot="100.00",
                total_amount="1100.00",
                contact_name="Asha Verma",
                contact_email="asha@example.com",
                contact_whatsapp="+919876543210",
                status=ConsultationBooking.Status.CONFIRMED,
            )
            conversation_for_booking(booking)

        with CaptureQueriesContext(connection) as many:
            response = self.client.get(url)
        assert response.status_code == 200
        assert len(response.json()["data"]) == 6
        assert len(many) == len(single)

    def test_conversation_reports_counterpart_online_status(self):
        self.client.force_authenticate(self.customer)
        url = f"/api/v1/conversations/{self.conversation.id}/"

        offline = self.client.get(url).json()["data"]
        assert offline["counterpart_is_online"] is False
        assert offline["counterpart_last_seen_at"] is None

        touch_presence(self.conversation, self.astrologer.user)

        online = self.client.get(url).json()["data"]
        assert online["counterpart_is_online"] is True
        assert online["counterpart_last_seen_at"] is not None

    def test_only_participants_can_list_or_open_the_thread(self):
        for user, expected in (
            (self.customer, 1),
            (self.astrologer.user, 1),
            (self.other_customer, 0),
            (self.other_astrologer.user, 0),
            (self.admin, 0),
        ):
            self.client.force_authenticate(user)
            listed = self.client.get("/api/v1/conversations/")
            assert listed.status_code == 200
            assert listed.json()["meta"]["total_items"] == expected, user.email

        self.client.force_authenticate(self.admin)
        detail = self.client.get(f"/api/v1/conversations/{self.conversation.id}/")
        assert detail.status_code == 404


class ChatRestTests(ChatBase):
    def _send(self, user, body="Namaste", **extra):
        self.client.force_authenticate(user)
        return self.client.post(
            f"/api/v1/conversations/{self.conversation.id}/messages/",
            {"body": body, **extra},
            format="json",
        )

    def test_message_updates_counters_and_notifies_the_counterpart(self):
        response = self._send(self.customer, body="Namaste, looking forward to it.")
        assert response.status_code == 201, response.json()
        assert response.json()["data"]["is_mine"] is True

        self.conversation.refresh_from_db()
        assert self.conversation.astrologer_unread_count == 1
        assert self.conversation.customer_unread_count == 0
        assert self.conversation.last_message_at is not None
        assert Notification.objects.filter(
            user=self.astrologer.user, type="chat.message"
        ).exists()

        self.client.force_authenticate(self.astrologer.user)
        thread = self.client.get(
            f"/api/v1/conversations/{self.conversation.id}/messages/"
        )
        assert thread.status_code == 200
        assert thread.json()["data"][-1]["body"] == "Namaste, looking forward to it."
        assert thread.json()["data"][-1]["is_mine"] is False

        read = self.client.post(
            f"/api/v1/conversations/{self.conversation.id}/read/",
            {"message_id": response.json()["data"]["id"]},
            format="json",
        )
        assert read.status_code == 200
        self.conversation.refresh_from_db()
        assert self.conversation.astrologer_unread_count == 0
        assert Message.objects.get(pk=response.json()["data"]["id"]).read_at is not None

    def test_non_participants_are_refused_everywhere(self):
        for intruder in (self.other_customer, self.other_astrologer.user, self.admin):
            self.client.force_authenticate(intruder)
            conversation_id = self.conversation.id
            assert (
                self.client.get(f"/api/v1/conversations/{conversation_id}/").status_code
                == 404
            )
            assert (
                self.client.get(
                    f"/api/v1/conversations/{conversation_id}/messages/"
                ).status_code
                == 404
            )
            assert (
                self.client.post(
                    f"/api/v1/conversations/{conversation_id}/messages/",
                    {"body": "let me in"},
                    format="json",
                ).status_code
                == 404
            )
            assert (
                self.client.post(
                    f"/api/v1/conversations/{conversation_id}/read/", {}, format="json"
                ).status_code
                == 404
            )

    def test_super_admin_has_no_chat_endpoint_for_message_bodies(self):
        self.client.force_authenticate(self.admin)
        for path in (
            "/api/v1/admin/conversations/",
            "/api/v1/admin/messages/",
            f"/api/v1/conversations/{self.conversation.id}/messages/",
        ):
            assert self.client.get(path).status_code in {404, 403}, path

    def test_message_validation_and_locked_conversations(self):
        empty = self._send(self.customer, body="   ")
        assert empty.status_code == 400

        too_long = self._send(self.customer, body="x" * 4001)
        assert too_long.status_code == 422
        assert too_long.json()["code"] == "MESSAGE_TOO_LONG"

        self.conversation.is_locked = True
        self.conversation.save(update_fields=["is_locked"])
        locked = self._send(self.customer, body="Hello")
        assert locked.status_code == 422
        assert locked.json()["code"] == "CONVERSATION_LOCKED"

    def test_attachment_upload_and_participant_only_download(self):
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        self.client.force_authenticate(self.customer)
        upload = SimpleUploadedFile(
            "note.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"
        )
        with self.settings(CHAT_MEDIA_ROOT=media_root):
            uploaded = self.client.post(
                f"/api/v1/conversations/{self.conversation.id}/attachments/",
                {"file": upload},
                format="multipart",
            )
            assert uploaded.status_code == 201, uploaded.json()
            attachment_id = uploaded.json()["data"]["id"]

            sent = self._send(self.customer, body="The report is attached.", attachment_id=attachment_id)
            assert sent.status_code == 201, sent.json()
            message_id = sent.json()["data"]["id"]

            self.client.force_authenticate(self.astrologer.user)
            downloaded = self.client.get(
                f"/api/v1/conversations/{self.conversation.id}/messages/"
                f"{message_id}/attachment/"
            )
            assert downloaded.status_code == 200
            assert downloaded["Content-Type"].startswith("application/pdf")
            assert b"%PDF" in b"".join(downloaded.streaming_content)

            self.client.force_authenticate(self.other_astrologer.user)
            refused = self.client.get(
                f"/api/v1/conversations/{self.conversation.id}/messages/"
                f"{message_id}/attachment/"
            )
            assert refused.status_code == 404

    def test_attachment_type_and_size_limits(self):
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        self.client.force_authenticate(self.customer)
        bad = SimpleUploadedFile("run.exe", b"MZ", content_type="application/octet-stream")
        with self.settings(CHAT_MEDIA_ROOT=media_root):
            response = self.client.post(
                f"/api/v1/conversations/{self.conversation.id}/attachments/",
                {"file": bad},
                format="multipart",
            )
        assert response.status_code == 422
        assert response.json()["code"] == "UNSUPPORTED_FILE_TYPE"

    def test_ws_ticket_is_participant_only_single_use_and_expiring(self):
        self.client.force_authenticate(self.customer)
        issued = self.client.post(
            "/api/v1/chat/ws-ticket/",
            {"conversation_id": str(self.conversation.id)},
            format="json",
        )
        assert issued.status_code == 200
        ticket = issued.json()["data"]["ticket"]

        assert consume_ws_ticket(ticket, self.conversation.id) is not None
        assert consume_ws_ticket(ticket, self.conversation.id) is None

        expired, _ = create_ws_ticket(self.customer, self.conversation)
        from .models import ChatWsTicket

        ChatWsTicket.objects.filter(used_at__isnull=True).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        assert consume_ws_ticket(expired, self.conversation.id) is None

        self.client.force_authenticate(self.other_customer)
        refused = self.client.post(
            "/api/v1/chat/ws-ticket/",
            {"conversation_id": str(self.conversation.id)},
            format="json",
        )
        assert refused.status_code == 404


class ChatWebsocketTests(TransactionTestCase):
    def setUp(self):
        self.customer = make_user("asha@example.com", full_name="Asha Verma")
        astro_user = make_user(
            "ravi@example.com", role=User.Role.ASTROLOGER, full_name="Pandit Ravi"
        )
        self.astrologer = AstrologerProfile.objects.create(
            user=astro_user,
            display_name="Pandit Ravi",
            verification_status=AstrologerProfile.Verification.VERIFIED,
        )
        category = ConsultationCategory.objects.create(name="Career", slug="career")
        service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=category,
            title="45-min Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
        )
        booking = ConsultationBooking.objects.create(
            booking_number="CONS-2026-000321",
            customer=self.customer,
            astrologer=self.astrologer,
            service=service,
            category_name_snapshot="Career",
            service_title_snapshot="45-min Career Reading",
            mode="VIDEO",
            starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=3, minutes=45),
            astrologer_price_snapshot="1000.00",
            total_amount="1000.00",
            contact_name="Asha",
            contact_email="asha@example.com",
            contact_whatsapp="+919876543210",
            status=ConsultationBooking.Status.CONFIRMED,
        )
        self.conversation = conversation_for_booking(booking)

    def _communicator(self, ticket, conversation_id=None):
        conversation_id = conversation_id or self.conversation.id
        return WebsocketCommunicator(
            URLRouter(websocket_urlpatterns),
            f"/ws/chat/{conversation_id}/?ticket={ticket}",
        )

    async def _receive_type(self, communicator, event_type):
        for _ in range(8):
            payload = await communicator.receive_json_from(timeout=3)
            if payload.get("type") == event_type:
                return payload
        raise AssertionError(f"{event_type} not received")

    def test_invalid_ticket_is_closed_with_4401(self):
        async def scenario():
            communicator = self._communicator("not-a-real-ticket")
            connected, code = await communicator.connect()
            assert connected is False
            assert code == 4401

        async_to_sync(scenario)()

    def test_ticket_for_another_conversation_is_refused(self):
        other_booking = ConsultationBooking.objects.create(
            booking_number="CONS-2026-000322",
            customer=self.customer,
            astrologer=self.astrologer,
            service=self.conversation.consultation_booking.service,
            category_name_snapshot="Career",
            service_title_snapshot="Second reading",
            mode="VIDEO",
            starts_at=timezone.now() + timedelta(days=5),
            ends_at=timezone.now() + timedelta(days=5, minutes=45),
            astrologer_price_snapshot="1000.00",
            total_amount="1000.00",
            contact_name="Asha",
            contact_email="asha@example.com",
            contact_whatsapp="+919876543210",
            status=ConsultationBooking.Status.CONFIRMED,
        )
        other_conversation = conversation_for_booking(other_booking)
        ticket, _ = create_ws_ticket(self.customer, other_conversation)

        async def scenario():
            communicator = self._communicator(ticket, self.conversation.id)
            connected, code = await communicator.connect()
            assert connected is False
            assert code == 4401

        async_to_sync(scenario)()

    def test_two_participants_exchange_messages_and_read_receipts(self):
        customer_ticket, _ = create_ws_ticket(self.customer, self.conversation)
        astrologer_ticket, _ = create_ws_ticket(
            self.astrologer.user, self.conversation
        )

        async def scenario():
            customer_ws = self._communicator(customer_ticket)
            astrologer_ws = self._communicator(astrologer_ticket)
            assert (await customer_ws.connect())[0] is True
            assert (await astrologer_ws.connect())[0] is True
            await self._receive_type(customer_ws, "ready")
            await self._receive_type(astrologer_ws, "ready")

            await customer_ws.send_json_to(
                {"type": "message.send", "body": "Namaste", "client_id": "c-1"}
            )
            ack = await self._receive_type(customer_ws, "message.ack")
            assert ack["client_id"] == "c-1"
            created = await self._receive_type(astrologer_ws, "message.created")
            assert created["message"]["body"] == "Namaste"
            assert created["message"]["client_id"] == "c-1"

            await astrologer_ws.send_json_to(
                {
                    "type": "message.read",
                    "message_id": created["message"]["id"],
                }
            )
            receipt = await self._receive_type(customer_ws, "message.read")
            assert receipt["message_id"] == created["message"]["id"]

            await customer_ws.send_json_to({"type": "ping"})
            assert (await self._receive_type(customer_ws, "pong"))["type"] == "pong"

            await customer_ws.disconnect()
            await astrologer_ws.disconnect()

        async_to_sync(scenario)()
        message = Message.objects.get(body="Namaste")
        assert message.sender_id == self.customer.id
        assert message.read_at is not None

    def test_call_signals_are_relayed_and_not_stored(self):
        customer_ticket, _ = create_ws_ticket(self.customer, self.conversation)
        astrologer_ticket, _ = create_ws_ticket(
            self.astrologer.user, self.conversation
        )
        before = Message.objects.count()

        async def scenario():
            customer_ws = self._communicator(customer_ticket)
            astrologer_ws = self._communicator(astrologer_ticket)
            assert (await customer_ws.connect())[0] is True
            assert (await astrologer_ws.connect())[0] is True
            await self._receive_type(customer_ws, "ready")
            await self._receive_type(astrologer_ws, "ready")

            await customer_ws.send_json_to(
                {
                    "type": "call.offer",
                    "payload": {"kind": "video", "sdp": {"type": "offer", "sdp": "v=0"}},
                }
            )
            offer = await self._receive_type(astrologer_ws, "call.offer")
            assert offer["from_user_id"] == str(self.customer.id)
            assert offer["from_name"] == "Asha Verma"
            assert offer["payload"] == {
                "kind": "video",
                "sdp": {"type": "offer", "sdp": "v=0"},
            }

            await astrologer_ws.send_json_to({"type": "call.answer", "payload": {}})
            answer = await self._receive_type(customer_ws, "call.answer")
            assert answer["from_user_id"] == str(self.astrologer.user.id)

            await customer_ws.send_json_to({"type": "call.hangup", "payload": "bad"})
            refused = await self._receive_type(customer_ws, "error")
            assert refused["code"] == "BAD_CALL_PAYLOAD"

            await customer_ws.disconnect()
            await astrologer_ws.disconnect()

        async_to_sync(scenario)()
        assert Message.objects.count() == before


class NotificationPreferenceTests(TestCase):
    def setUp(self):
        self.user = make_user("asha@example.com", full_name="Asha")
        self.user.phone = "+919876543210"
        self.user.save(update_fields=["phone"])

    def test_optional_notifications_follow_preferences(self):
        NotificationPreference.objects.create(
            user=self.user, email_enabled=False, whatsapp_enabled=False
        )
        notify(
            self.user,
            type="chat.message",
            title="New message",
            body="Hello",
            transactional=False,
        )
        optional = Notification.objects.latest("created_at")
        assert NotificationDelivery.objects.filter(
            notification=optional, channel="EMAIL", status="SKIPPED"
        ).exists()
        assert NotificationDelivery.objects.filter(
            notification=optional, channel="WHATSAPP", status="SKIPPED"
        ).exists()

        notify(
            self.user,
            type="order.confirmed",
            title="Order confirmed",
            body="ISKON-1",
            transactional=True,
        )
        transactional = Notification.objects.latest("created_at")
        assert NotificationDelivery.objects.filter(
            notification=transactional, channel="EMAIL", status="SENT"
        ).exists()

    def test_whatsapp_skips_cleanly_when_unconfigured(self):
        notify(self.user, type="order.shipped", title="Shipped", body="On the way")
        notification = Notification.objects.latest("created_at")
        delivery = NotificationDelivery.objects.get(
            notification=notification, channel="WHATSAPP"
        )
        assert delivery.status == NotificationDelivery.Status.SKIPPED
        assert "not configured" in delivery.error

    def test_preferences_endpoint(self):
        client = APIClient()
        client.force_authenticate(self.user)
        fetched = client.get("/api/v1/notification-preferences/")
        assert fetched.status_code == 200
        assert fetched.json()["data"]["email_enabled"] is True

        patched = client.patch(
            "/api/v1/notification-preferences/",
            {"email_enabled": False},
            format="json",
        )
        assert patched.status_code == 200
        assert patched.json()["data"]["email_enabled"] is False
        assert NotificationPreference.objects.get(user=self.user).email_enabled is False


class DirectConversationTests(ChatBase):
    def test_customer_starts_direct_thread_once(self):
        self.client.force_authenticate(self.customer)
        payload = {"astrologer": self.astrologer.slug}
        first = self.client.post("/api/v1/conversations/start/", payload, format="json")
        assert first.status_code == 201, first.content
        conversation_id = first.json()["data"]["id"]
        assert Conversation.objects.filter(
            customer=self.customer,
            astrologer=self.astrologer,
            consultation_booking__isnull=True,
        ).count() == 1

        second = self.client.post("/api/v1/conversations/start/", payload, format="json")
        assert second.status_code == 201
        assert second.json()["data"]["id"] == conversation_id

    def test_customer_can_send_in_direct_thread(self):
        self.client.force_authenticate(self.customer)
        created = self.client.post(
            "/api/v1/conversations/start/",
            {"astrologer": self.astrologer.slug},
            format="json",
        )
        conversation_id = created.json()["data"]["id"]
        sent = self.client.post(
            f"/api/v1/conversations/{conversation_id}/messages/",
            {"body": "Namaste, I have a question."},
            format="json",
        )
        assert sent.status_code == 201, sent.content
        assert sent.json()["data"]["body"] == "Namaste, I have a question."

    def test_only_customers_start_direct_threads(self):
        self.client.force_authenticate(self.astrologer.user)
        response = self.client.post(
            "/api/v1/conversations/start/",
            {"astrologer": self.astrologer.slug},
            format="json",
        )
        assert response.status_code == 403
