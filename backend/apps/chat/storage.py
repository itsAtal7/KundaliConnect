"""Private storage for chat attachments."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage

ATTACHMENT_MAX_BYTES_KEY = "CHAT_ATTACHMENT_MAX_BYTES"
ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


def private_chat_storage() -> FileSystemStorage:
    """Resolved per access so tests and settings overrides take effect."""
    return FileSystemStorage(
        location=settings.CHAT_MEDIA_ROOT, base_url=None
    )
