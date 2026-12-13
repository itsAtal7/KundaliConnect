"""WhatsApp Cloud API adapter (FR-NOTI-03).

Disabled unless WHATSAPP_PHONE_ID and WHATSAPP_TOKEN are set. Template messages
still need provider approval, so the adapter sends plain text only in sandbox
setups and never blocks the caller.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(settings.WHATSAPP_PHONE_ID and settings.WHATSAPP_TOKEN)


def send_text(to: str, body: str) -> str:
    """Return the provider message id. Raises on transport failure."""
    if not is_configured():
        raise RuntimeError("WhatsApp is not configured.")
    url = f"{settings.WHATSAPP_API_URL.rstrip('/')}/{settings.WHATSAPP_PHONE_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to.lstrip("+"),
        "type": "text",
        "text": {"preview_url": False, "body": body[:1024]},
    }
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST"
    )
    request.add_header("Content-Type", "application/json")
    request.add_header("Authorization", f"Bearer {settings.WHATSAPP_TOKEN}")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode())
    except (urllib.error.URLError, ValueError, TimeoutError) as exc:
        raise RuntimeError(str(exc)) from exc
    messages = data.get("messages") or []
    return str(messages[0].get("id") or "") if messages else ""
