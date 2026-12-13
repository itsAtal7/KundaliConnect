"""Mandated permission case 7: unauthorized WebSocket connect (PERMISSIONS.md §9)."""
from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase

from apps.chat.models import Conversation
from apps.chat.routing import websocket_urlpatterns
from apps.chat.services import create_ws_ticket, conversation_for_booking

from .base import make_astrologer, make_booking, make_user

CLOSE_CODES = {4401, 4403}


class ChatWebsocketPermissionTests(TransactionTestCase):
    def setUp(self):
        self.customer = make_user("asha@example.com", name="Asha Verma")
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.booking = make_booking(self.customer, self.astrologer)
        self.conversation = conversation_for_booking(self.booking)
        self.other_conversation = Conversation.objects.create(
            customer=self.customer,
            astrologer=self.astrologer,
            subject="Another thread",
        )

    def _connect(self, conversation_id, ticket):
        communicator = WebsocketCommunicator(
            URLRouter(websocket_urlpatterns),
            f"/ws/chat/{conversation_id}/?ticket={ticket}",
        )
        return communicator.connect()

    def test_case_7_connect_without_valid_ticket_is_closed(self):
        async def scenario():
            connected, code = await self._connect(self.conversation.id, "garbage")
            assert connected is False
            assert code in CLOSE_CODES

        async_to_sync(scenario)()

    def test_ticket_for_another_conversation_is_refused(self):
        ticket, _ = create_ws_ticket(self.customer, self.other_conversation)

        async def scenario():
            connected, code = await self._connect(self.conversation.id, ticket)
            assert connected is False
            assert code in CLOSE_CODES

        async_to_sync(scenario)()

    def test_anonymous_has_no_ticket_and_cannot_connect(self):
        async def scenario():
            connected, code = await self._connect(self.conversation.id, "")
            assert connected is False
            assert code in CLOSE_CODES

        async_to_sync(scenario)()
