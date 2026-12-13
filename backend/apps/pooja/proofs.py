"""Private storage and short-lived tokens for pooja proof media."""
from django.conf import settings
from django.core import signing
from django.core.files.storage import FileSystemStorage

PROOF_TOKEN_SALT = "pooja-proof-download"


def private_proof_storage() -> FileSystemStorage:
    """Resolved at access time so tests can point PRIVATE_MEDIA_ROOT elsewhere."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


def build_proof_token(update) -> str:
    return signing.dumps(
        {"booking_id": str(update.booking_id), "update_id": str(update.id)},
        salt=PROOF_TOKEN_SALT,
    )


def verify_proof_token(token: str, booking_id, update_id) -> bool:
    try:
        payload = signing.loads(
            token,
            salt=PROOF_TOKEN_SALT,
            max_age=settings.POOJA_PROOF_TOKEN_TTL_SECONDS,
        )
    except (signing.BadSignature, signing.SignatureExpired):
        return False
    return (
        payload.get("booking_id") == str(booking_id)
        and payload.get("update_id") == str(update_id)
    )


def proof_download_path(update) -> str:
    return (
        f"/api/v1/pooja-bookings/{update.booking_id}/updates/{update.id}/proof/"
        f"?token={build_proof_token(update)}"
    )
