import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from .models import EmailToken

EMAIL_VERIFY_TTL = timedelta(hours=24)
PASSWORD_RESET_TTL = timedelta(hours=2)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_token(user, purpose: str, ttl: timedelta) -> str:
    """Create a token row and return the raw token (emailed, never stored)."""
    raw = secrets.token_urlsafe(32)
    EmailToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_token(raw),
        expires_at=timezone.now() + ttl,
    )
    return raw


def consume_token(raw: str, purpose: str):
    """Mark a valid token used and return its row, else None."""
    token = (
        EmailToken.objects.filter(
            token_hash=hash_token(raw), purpose=purpose, used_at__isnull=True
        )
        .select_related("user")
        .first()
    )
    if token is None or token.expires_at < timezone.now():
        return None
    token.used_at = timezone.now()
    token.save(update_fields=["used_at", "updated_at"])
    return token
