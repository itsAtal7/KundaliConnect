"""Private storage and short-lived tokens for consultation report PDFs."""
from django.conf import settings
from django.core import signing
from django.core.files.storage import FileSystemStorage

REPORT_TOKEN_SALT = "consultation-report-download"


def private_report_storage() -> FileSystemStorage:
    """Resolved at file access time so tests/overrides can move the root."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


def build_report_token(booking) -> str:
    return signing.dumps({"booking_id": str(booking.id)}, salt=REPORT_TOKEN_SALT)


def verify_report_token(token: str, booking_id) -> bool:
    try:
        payload = signing.loads(
            token,
            salt=REPORT_TOKEN_SALT,
            max_age=settings.REPORT_TOKEN_TTL_SECONDS,
        )
    except (signing.BadSignature, signing.SignatureExpired):
        return False
    return payload.get("booking_id") == str(booking_id)


def report_download_path(booking) -> str:
    return f"/api/v1/bookings/{booking.id}/report/?token={build_report_token(booking)}"
