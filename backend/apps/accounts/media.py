"""Avatar upload validation and storage for customer and astrologer accounts."""
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

from apps.common.exceptions import APIError, BusinessRuleViolation
from apps.common.imaging import (
    ALLOWED_IMAGE_CONTENT_TYPES,
    ALLOWED_IMAGE_EXTENSIONS,
    sniff_content_type,
    strip_jpeg_metadata,
    strip_png_metadata,
)


def avatar_storage() -> FileSystemStorage:
    """Resolved per call so tests and settings overrides take effect."""
    return FileSystemStorage(
        location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL
    )


def save_avatar(user, upload) -> str:
    """Validate, strip metadata, store and return the public avatar URL."""
    limit = settings.AVATAR_MAX_BYTES
    if upload.size > limit:
        raise BusinessRuleViolation(
            f"Profile photos must be {limit // (1024 * 1024)} MB or smaller.",
            code="FILE_TOO_LARGE",
        )
    if upload.size == 0:
        raise APIError(
            "The image file is empty.",
            code="VALIDATION_ERROR",
            errors={"avatar": ["Empty file."]},
        )

    name = (upload.name or "").lower()
    extension = name[name.rfind(".") :] if "." in name else ""
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise APIError(
            "Upload a JPG, PNG or WebP image.",
            code="VALIDATION_ERROR",
            errors={"avatar": ["Unsupported file type."]},
        )

    data = upload.read()
    sniffed = sniff_content_type(data)
    declared = (getattr(upload, "content_type", "") or "").lower()
    if sniffed is None or (declared and declared != sniffed):
        raise APIError(
            "The file is not a valid JPG, PNG or WebP image.",
            code="VALIDATION_ERROR",
            errors={"avatar": ["Content does not match the file type."]},
        )
    if sniffed == "image/jpeg":
        data = strip_jpeg_metadata(data)
    elif sniffed == "image/png":
        data = strip_png_metadata(data)

    extension = ALLOWED_IMAGE_CONTENT_TYPES[sniffed]
    stored_name = f"avatars/{user.id}/{uuid.uuid4().hex}{extension}"
    storage = avatar_storage()
    stored = storage.save(stored_name, ContentFile(data))
    return storage.url(stored)


def delete_avatar_file(avatar_url: str) -> None:
    """Delete a stored avatar file (ignores empty or external URLs)."""
    if not avatar_url:
        return
    marker = f"{settings.MEDIA_URL.rstrip('/')}/"
    if marker not in avatar_url:
        return
    path = avatar_url.split(marker, 1)[1]
    if not path.startswith("avatars/"):
        return
    avatar_storage().delete(path)
