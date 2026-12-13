"""Dependency-free invoice PDF writer (FR-PAY-08, BR-053).

No PDF library is installed, so this writes a small, valid PDF 1.4 document with
the standard Helvetica fonts. Non-Latin characters are transliterated away; the
invoice is a plain text document by design.
"""
import unicodedata
from datetime import datetime
from decimal import Decimal
from io import BytesIO

from django.conf import settings

PAGE_WIDTH = 595.28
PAGE_HEIGHT = 841.89
MARGIN = 44

REPLACEMENTS = {
    "\u20b9": "Rs. ",
    "\u2014": "-",
    "\u2013": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
}


def _pdf_text(value) -> str:
    text = str(value or "")
    for source, target in REPLACEMENTS.items():
        text = text.replace(source, target)
    normalized = unicodedata.normalize("NFKD", text)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    return ascii_only.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _money(value) -> str:
    amount = Decimal(str(value or 0))
    return f"Rs. {amount:,.2f}"


class _Page:
    def __init__(self):
        self.ops: list[str] = []
        self.y = PAGE_HEIGHT - MARGIN

    def text(self, x, y, value, *, size=10, bold=False, gray=0.0):
        font = "F2" if bold else "F1"
        self.ops.append(
            f"BT {gray:.2f} g /{font} {size} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm "
            f"({_pdf_text(value)}) Tj ET"
        )

    def rule(self, y, *, width=None, gray=0.78):
        end = width if width is not None else PAGE_WIDTH - MARGIN
        self.ops.append(
            f"{gray:.2f} G 0.6 w {MARGIN} {y:.2f} m {end:.2f} {y:.2f} l S"
        )


class InvoiceBuilder:
    def __init__(self):
        self.pages: list[_Page] = [_Page()]

    @property
    def page(self) -> _Page:
        return self.pages[-1]

    def new_page(self):
        self.pages.append(_Page())

    def build(self) -> bytes:
        objects: list[bytes] = []

        def obj(body: str) -> int:
            objects.append(body.encode("latin-1"))
            return len(objects)

        catalog_id = obj("<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(b"")  # placeholder for the page tree (object 2)
        font_regular = obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        font_bold = obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

        page_ids: list[int] = []
        for page in self.pages:
            stream = "\n".join(page.ops).encode("latin-1")
            content_id = obj(
                f"<< /Length {len(stream)} >>\nstream\n{stream.decode('latin-1')}\nendstream"
            )
            objects.append(b"")
            page_id = len(objects)
            objects[page_id - 1] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH:.2f} {PAGE_HEIGHT:.2f}] "
                f"/Resources << /Font << /F1 {font_regular} 0 R /F2 {font_bold} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("latin-1")
            page_ids.append(page_id)

        kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
        objects[1] = (
            f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")
        )

        buffer = BytesIO()
        buffer.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for number, body in enumerate(objects, start=1):
            offsets.append(buffer.tell())
            buffer.write(f"{number} 0 obj\n".encode("latin-1"))
            buffer.write(body)
            buffer.write(b"\nendobj\n")

        xref_at = buffer.tell()
        buffer.write(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
        buffer.write(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            buffer.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
        buffer.write(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
                f"startxref\n{xref_at}\n%%EOF\n"
            ).encode("latin-1")
        )
        return buffer.getvalue()


def _address_lines(snapshot: dict) -> list[str]:
    lines = [snapshot.get("recipient_name", "")]
    for key in ("line1", "line2", "landmark"):
        if snapshot.get(key):
            lines.append(snapshot[key])
    lines.append(
        f"{snapshot.get('city', '')}, {snapshot.get('state', '')} {snapshot.get('pincode', '')}".strip(
            ", "
        )
    )
    if snapshot.get("country"):
        lines.append(str(snapshot["country"]))
    return [line for line in lines if line]


def render_invoice(order) -> bytes:
    builder = InvoiceBuilder()
    page = builder.page

    gstin = getattr(settings, "GSTIN", "")
    prefix = getattr(settings, "INVOICE_PREFIX", "INV")
    invoice_number = f"{prefix}-{order.order_number}"
    placed = order.placed_at or order.created_at

    page.text(MARGIN, page.y, "Ujjain", size=20, bold=True)
    page.y -= 18
    page.text(MARGIN, page.y, "Astrology . Spirituality . Remedies", size=9, gray=0.35)
    page.y -= 14
    page.text(MARGIN, page.y, "Sacred products shipped from Ujjain, Madhya Pradesh", size=9, gray=0.35)

    page.text(330, PAGE_HEIGHT - MARGIN, "TAX INVOICE" if gstin else "INVOICE", size=14, bold=True)
    page.text(330, PAGE_HEIGHT - MARGIN - 20, f"Invoice no: {invoice_number}", size=9)
    page.text(330, PAGE_HEIGHT - MARGIN - 34, f"Order no: {order.order_number}", size=9)
    page.text(330, PAGE_HEIGHT - MARGIN - 48, f"Date: {placed:%d %b %Y}", size=9)
    page.text(
        330,
        PAGE_HEIGHT - MARGIN - 62,
        f"Payment: {str(order.payment_status).replace('_', ' ').title()}",
        size=9,
    )
    if gstin:
        page.text(330, PAGE_HEIGHT - MARGIN - 76, f"GSTIN: {gstin}", size=9)

    page.y = PAGE_HEIGHT - MARGIN - 110
    page.text(MARGIN, page.y, "Billed to", size=9, bold=True)
    page.y -= 14
    for line in _address_lines(order.shipping_address_snapshot):
        page.text(MARGIN, page.y, line, size=9)
        page.y -= 12
    page.text(MARGIN, page.y, order.contact_phone, size=9)
    page.y -= 12
    page.text(MARGIN, page.y, order.contact_email, size=9)
    page.y -= 26

    def table_header():
        page.text(MARGIN, page.y, "Item", size=9, bold=True)
        page.text(360, page.y, "Qty", size=9, bold=True)
        page.text(405, page.y, "Rate", size=9, bold=True)
        page.text(485, page.y, "Amount", size=9, bold=True)
        page.y -= 6
        page.rule(page.y)
        page.y -= 14

    table_header()
    for item in order.items.all():
        if page.y < 180:
            builder.new_page()
            page = builder.page
            page.text(MARGIN, page.y, f"{invoice_number} (continued)", size=9, gray=0.4)
            page.y -= 20
            table_header()
        name = item.product_name_snapshot
        if len(name) > 46:
            name = name[:43] + "..."
        page.text(MARGIN, page.y, name, size=9)
        page.text(360, page.y, item.quantity, size=9)
        page.text(405, page.y, _money(item.unit_price_snapshot), size=9)
        page.text(485, page.y, _money(item.line_total), size=9)
        page.y -= 13
        page.text(MARGIN, page.y, f"SKU {item.sku_snapshot}", size=7, gray=0.45)
        page.y -= 15

    if page.y < 220:
        builder.new_page()
        page = builder.page

    page.rule(page.y)
    page.y -= 16

    def total_row(label, value, *, bold=False, size=9):
        page.text(360, page.y, label, size=size, bold=bold)
        page.text(485, page.y, _money(value), size=size, bold=bold)
        page.y -= 14

    total_row("Subtotal", order.subtotal)
    total_row("Platform fee", order.platform_fee_total)
    total_row(
        "Shipping",
        order.shipping_total,
    )
    if order.discount_total:
        total_row("Discount", f"-{order.discount_total}")
    page.y -= 4
    page.rule(page.y)
    page.y -= 16
    total_row("Total paid", order.grand_total, bold=True, size=11)

    page.y -= 8
    page.text(
        360,
        page.y,
        f"GST included: {_money(order.tax_total)}",
        size=9,
        gray=0.35,
    )
    page.y -= 30

    refunds = list(order.refunds.all())
    if refunds:
        page.text(MARGIN, page.y, "Refunds", size=9, bold=True)
        page.y -= 14
        for refund in refunds:
            when = refund.processed_at or refund.created_at
            page.text(
                MARGIN,
                page.y,
                f"{refund.refund_number} . {_money(refund.amount)} . "
                f"{str(refund.status).title()} . {when:%d %b %Y}",
                size=9,
            )
            page.y -= 12
        page.y -= 12

    page.rule(page.y)
    page.y -= 14
    page.text(
        MARGIN,
        page.y,
        "Prices are GST-inclusive; the GST component above is shown for information.",
        size=8,
        gray=0.4,
    )
    page.y -= 11
    page.text(
        MARGIN,
        page.y,
        "Platform fee is charged on top of the astrologer price (OD-02).",
        size=8,
        gray=0.4,
    )
    page.y -= 11
    page.text(
        MARGIN,
        page.y,
        "This is a computer-generated invoice. Spiritual products are not a substitute for medical advice.",
        size=8,
        gray=0.4,
    )

    return builder.build()


def invoice_filename(order) -> str:
    stamp = datetime.now().strftime("%Y%m%d")
    return f"invoice-{order.order_number}-{stamp}.pdf"
