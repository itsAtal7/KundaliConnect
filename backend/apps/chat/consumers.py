import json
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.common.exceptions import BusinessRuleViolation, NotFound

from .realtime import group_name
from .services import (
    clear_presence,
    consume_ws_ticket,
    mark_read,
    send_message,
    touch_presence,
)


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """WS endpoint: identity comes from a single-use ticket, never from a URL token."""

    # WebRTC signaling is relayed only; the server never stores SDP or ICE.
    CALL_EVENTS = {
        "call.offer",
        "call.answer",
        "call.ice",
        "call.hangup",
        "call.reject",
        "call.busy",
    }

    async def connect(self):
        self.conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]
        query = parse_qs((self.scope.get("query_string") or b"").decode())
        ticket = (query.get("ticket") or [None])[0]

        resolved = await database_sync_to_async(consume_ws_ticket)(
            ticket, self.conversation_id
        )
        if resolved is None:
            await self.close(code=4401)
            return
        user, conversation = resolved
        if conversation.is_locked:
            await self.close(code=4409)
            return

        self.user = user
        self.conversation = conversation
        self.group = group_name(conversation.id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await database_sync_to_async(touch_presence)(conversation, user)
        await self.channel_layer.group_send(
            self.group,
            {
                "type": "chat.event",
                "payload": {
                    "type": "presence",
                    "user_id": str(user.id),
                    "status": "online",
                },
            },
        )
        await self.send_json(
            {
                "type": "ready",
                "conversation_id": str(conversation.id),
                "unread": conversation.unread_for(user),
            }
        )

    async def disconnect(self, code):
        conversation = getattr(self, "conversation", None)
        user = getattr(self, "user", None)
        if conversation is None or user is None:
            return
        await database_sync_to_async(clear_presence)(conversation, user)
        await self.channel_layer.group_discard(self.group, self.channel_name)
        await self.channel_layer.group_send(
            self.group,
            {
                "type": "chat.event",
                "payload": {
                    "type": "presence",
                    "user_id": str(user.id),
                    "status": "offline",
                },
            },
        )

    async def receive_json(self, content, **kwargs):
        event = content.get("type")
        if event == "ping":
            await self.send_json({"type": "pong"})
            return
        if event == "typing":
            await database_sync_to_async(touch_presence)(self.conversation, self.user)
            await self.channel_layer.group_send(
                self.group,
                {
                    "type": "chat.event",
                    "payload": {
                        "type": "typing",
                        "user_id": str(self.user.id),
                        "is_typing": bool(content.get("is_typing")),
                    },
                },
            )
            return
        if event in self.CALL_EVENTS:
            if self.conversation.is_locked:
                await self.send_json(
                    {
                        "type": "error",
                        "code": "CONVERSATION_LOCKED",
                        "detail": "This conversation is locked.",
                    }
                )
                return
            payload = content.get("payload")
            if not isinstance(payload, dict):
                await self.send_json(
                    {
                        "type": "error",
                        "code": "BAD_CALL_PAYLOAD",
                        "detail": "Call payload must be an object.",
                    }
                )
                return
            await self.channel_layer.group_send(
                self.group,
                {
                    "type": "chat.event",
                    "payload": {
                        "type": event,
                        "from_user_id": str(self.user.id),
                        "from_name": self.user.full_name,
                        "payload": payload,
                    },
                },
            )
            return
        if event == "message.read":
            message_id = content.get("message_id")
            if message_id:
                try:
                    await database_sync_to_async(mark_read)(
                        self.conversation, self.user, message_id=message_id
                    )
                except (NotFound, ValueError):
                    pass
            return
        if event == "message.send":
            try:
                message = await database_sync_to_async(send_message)(
                    self.conversation,
                    self.user,
                    body=content.get("body") or "",
                    attachment_id=content.get("attachment_id"),
                    client_id=content.get("client_id") or "",
                )
            except BusinessRuleViolation as exc:
                await self.send_json(
                    {"type": "error", "code": exc.code, "detail": str(exc.detail)}
                )
                return
            except NotFound:
                await self.send_json(
                    {
                        "type": "error",
                        "code": "ATTACHMENT_NOT_FOUND",
                        "detail": "Attachment not found.",
                    }
                )
                return
            await self.send_json(
                {
                    "type": "message.ack",
                    "message_id": str(message.id),
                    "client_id": message.client_id,
                }
            )
            return
        await self.send_json(
            {"type": "error", "code": "UNKNOWN_EVENT", "detail": "Unknown event type."}
        )

    async def chat_event(self, event):
        await self.send_json(event["payload"])
