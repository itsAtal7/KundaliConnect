"""Channel-layer fan-out used by both REST and WebSocket sends."""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def group_name(conversation_id) -> str:
    return f"chat_{str(conversation_id).replace('-', '')}"


def _send(group: str, payload: dict) -> None:
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(group, {"type": "chat.event", "payload": payload})
    except Exception as exc:  # pragma: no cover - transport dependent
        logger.warning("Chat broadcast failed: %s", exc)


def message_payload(message) -> dict:
    from .serializers import MessageSerializer

    data = MessageSerializer(message).data
    return {"type": "message.created", "message": data}


def broadcast_message(conversation, message) -> None:
    _send(group_name(conversation.id), message_payload(message))


def broadcast_presence(conversation, user_id, status: str) -> None:
    _send(
        group_name(conversation.id),
        {"type": "presence", "user_id": str(user_id), "status": status},
    )


def broadcast_read(conversation, message_id, user_id) -> None:
    from django.utils import timezone

    _send(
        group_name(conversation.id),
        {
            "type": "message.read",
            "message_id": str(message_id),
            "user_id": str(user_id),
            "read_at": timezone.now().isoformat(),
        },
    )
