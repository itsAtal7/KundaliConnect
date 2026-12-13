"""Small helpers for validating and cleaning uploaded images.

No image library is installed, so checks use the bytes themselves: magic-byte
sniffing, plus removal of JPEG EXIF and PNG text/exif chunks.
"""

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def sniff_content_type(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def strip_jpeg_metadata(data: bytes) -> bytes:
    """Rewrite the JPEG without APP1/EXIF segments (keeps image data intact)."""
    out = bytearray(data[:2])
    index = 2
    while index + 4 <= len(data):
        if data[index] != 0xFF:
            break
        marker = data[index + 1]
        if marker == 0xDA:  # start of scan; copy the rest untouched
            out += data[index:]
            return bytes(out)
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            out += data[index : index + 2]
            index += 2
            continue
        length = int.from_bytes(data[index + 2 : index + 4], "big")
        end = index + 2 + length
        if length < 2 or end > len(data):
            break
        segment = data[index:end]
        if marker == 0xE1 and segment[4:10] == b"Exif\x00\x00":
            index = end
            continue
        out += segment
        index = end
    return bytes(out)


def strip_png_metadata(data: bytes) -> bytes:
    """Drop eXIf and text chunks from a PNG."""
    out = bytearray(data[:8])
    index = 8
    while index + 8 <= len(data):
        length = int.from_bytes(data[index : index + 4], "big")
        chunk_type = data[index + 4 : index + 8]
        end = index + 12 + length
        if end > len(data):
            out += data[index:]
            break
        if chunk_type in (b"eXIf", b"tEXt", b"iTXt", b"zTXt"):
            index = end
            continue
        out += data[index:end]
        index = end
    return bytes(out)
