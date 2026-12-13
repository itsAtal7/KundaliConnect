"""Minimal Razorpay REST adapter (orders + payment lookup) and signatures.

No SDK dependency: the three calls Phase 2 needs are simple JSON endpoints.
Payment amounts are always integer paise derived from the database record.
"""
import base64
import hmac
import json
import urllib.error
import urllib.request
from hashlib import sha256

from django.conf import settings


class GatewayError(RuntimeError):
    """The gateway could not be reached or returned an error."""


def is_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _request(method: str, path: str, payload: dict | None = None) -> dict:
    if not is_configured():
        raise GatewayError("Razorpay keys are not configured.")

    url = f"{settings.RAZORPAY_API_BASE.rstrip('/')}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    credentials = f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}"
    request.add_header(
        "Authorization",
        f"Basic {base64.b64encode(credentials.encode()).decode()}",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        raise GatewayError(f"Razorpay returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GatewayError(f"Razorpay is unreachable: {exc.reason}") from exc
    except (ValueError, TimeoutError) as exc:
        raise GatewayError("Razorpay returned an unreadable response.") from exc


def create_order(amount_paise: int, receipt: str, notes: dict | None = None) -> dict:
    return _request(
        "POST",
        "/orders",
        {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "payment_capture": 1,
            "notes": notes or {},
        },
    )


def fetch_payment(gateway_payment_id: str) -> dict:
    return _request("GET", f"/payments/{gateway_payment_id}")


def create_refund(gateway_payment_id: str, amount_paise: int, notes: dict | None = None) -> dict:
    """Send a full or partial refund for a captured payment."""
    return _request(
        "POST",
        f"/payments/{gateway_payment_id}/refund",
        {"amount": amount_paise, "notes": notes or {}},
    )


def verify_checkout_signature(
    gateway_order_id: str, gateway_payment_id: str, signature: str
) -> bool:
    if not (gateway_order_id and gateway_payment_id and signature):
        return False
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(),
        f"{gateway_order_id}|{gateway_payment_id}".encode(),
        sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not (secret and signature):
        return False
    expected = hmac.new(secret.encode(), raw_body, sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
