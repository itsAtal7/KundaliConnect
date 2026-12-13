"""Application-layer Fernet encryption for sensitive fields (ADR-009).

Keys come from ``settings.FERNET_KEYS`` (comma-separated env var). The first
key encrypts; every key decrypts so rotations stay backward compatible.
Without configured keys a key derived from SECRET_KEY is used for local dev.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings


def generate_key() -> str:
    return Fernet.generate_key().decode()


def _keys() -> list[str]:
    configured = [key for key in getattr(settings, "FERNET_KEYS", []) if key]
    if configured:
        return configured
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return [base64.urlsafe_b64encode(digest).decode()]


def _fernet() -> MultiFernet:
    return MultiFernet([Fernet(key) for key in _keys()])


def encrypt(value: str) -> str:
    """Encrypt a string; returns a url-safe token."""
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    """Decrypt a token produced by :func:`encrypt`."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Encrypted value could not be decrypted.") from exc
