"""Product image upload validation and storage (FR-CAT-07).

No image library is installed, so validation is done on the bytes themselves:
size limit, extension allowlist and magic-byte sniffing. JPEG APP1/EXIF and PNG
text/exif chunks are dropped before storage so camera metadata is not published.
WebP files are stored as sent; a re-encode pipeline needs Pillow (deferred).
"""
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

from apps.common.exceptions import APIError, BusinessRuleViolation
from apps.common.imaging import (  # re-exported for existing imports
    sniff_content_type,
    strip_jpeg_metadata,
    strip_png_metadata,
)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def public_image_storage() -> FileSystemStorage:
    """Resolved per call so tests and settings overrides take effect."""
    return FileSystemStorage(
        location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL
    )


def delete_product_image_file(image_url: str) -> None:
    """Delete the stored file behind a product image URL (ignores external URLs)."""
    if not image_url:
        return
    marker = f"{settings.MEDIA_URL.rstrip('/')}/"
    if marker not in image_url:
        return
    path = image_url.split(marker, 1)[1]
    if not path.startswith("products/"):
        return
    public_image_storage().delete(path)


def save_product_image(product, upload, *, request=None) -> str:
    """Validate, strip metadata, store and return the public image URL."""
    limit = settings.PRODUCT_IMAGE_MAX_BYTES
    if upload.size > limit:
        raise BusinessRuleViolation(
            f"Images must be {limit // (1024 * 1024)} MB or smaller.",
            code="FILE_TOO_LARGE",
        )
    if upload.size == 0:
        raise APIError(
            "The image file is empty.",
            code="VALIDATION_ERROR",
            errors={"image": ["Empty file."]},
        )

    name = (upload.name or "").lower()
    extension = name[name.rfind(".") :] if "." in name else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise APIError(
            "Upload a JPG, PNG or WebP image.",
            code="VALIDATION_ERROR",
            errors={"image": ["Unsupported file type."]},
        )

    data = upload.read()
    sniffed = sniff_content_type(data)
    declared = (getattr(upload, "content_type", "") or "").lower()
    if sniffed is None or (declared and declared != sniffed):
        raise APIError(
            "The file is not a valid JPG, PNG or WebP image.",
            code="VALIDATION_ERROR",
            errors={"image": ["Content does not match the file type."]},
        )
    if sniffed == "image/jpeg":
        data = strip_jpeg_metadata(data)
        extension = ".jpg"
    elif sniffed == "image/png":
        data = strip_png_metadata(data)
        extension = ".png"
    else:
        extension = ".webp"

    stored_name = f"products/{product.id}/{uuid.uuid4().hex}{extension}"
    storage = public_image_storage()
    stored = storage.save(stored_name, ContentFile(data))
    # Keep the URL relative. The frontend and the API share one origin, so a
    # stored host (localhost, staging, production) would break after a move.
    return storage.url(stored)
