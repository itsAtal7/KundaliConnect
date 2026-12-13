# OPEN DECISIONS

Decisions that are **not** defined by the PDF or the master prompt. Each has a recommendation so implementation can proceed; blocking items must be answered before the phase noted.

> Per master prompt rules, nothing here is silently decided. Defaults marked "interim" apply only until confirmed and are isolated so they can change cheaply.

---

## Answered (2026-12-05)

### ✅ OD-01 — Pooja management: **Option C — shared by Super Admin and astrologers**

Both Super Admin and astrologers can create/edit/delete pooja services and manage pooja bookings (confirm dates, assign practitioners, post status updates and proof). Same shared-ownership model as products:

- `pooja_services.owner_id` is recorded for reporting only and never restricts another astrologer or the admin.
- Any astrologer may edit any pooja service, price, availability and imagery.
- Any astrologer may view and operate any pooja booking (date confirmation, assignment, proof uploads, status transitions), because pooja fulfilment is shared operational work.
- Money remains restricted: refunds, fee/markup rules, and payment records are Super Admin only.
- Every privileged pooja action is audited (`pooja.status_change`, `pooja.proof_publish`, `pooja_service.*`).

**Affects:** `PERMISSIONS.md` §3–4, `REQUIREMENTS.md` FR-POO-06, `API_DOCUMENTATION.md` §5, Phase 3 tests.

---

### ✅ OD-02 — Pricing: **astrologer sets the price, platform fee is added on top and shown separately**

**Model (normative):**

1. Every sellable (product, consultation service, pooja service) carries an **astrologer price**: `price`, plus optional `discount_price`. This is what the astrologer earns.
2. The platform adds a **platform fee** on top, from `commission_rules`: scope GLOBAL / CATEGORY / ASTROLOGER, `fee_type` ∈ {PERCENT, FLAT}, `value`; global default **10%** *(config)*, admin-managed.
3. **Customer pays** `astrologer price (after discount) + platform fee`, with the fee shown as its own line on product, cart, checkout, booking and invoice.
4. Fee and astrologer price are **snapshotted** at order/booking creation; later rule changes never alter history.
5. Astrologer payout = astrologer price (post-discount). Platform revenue = platform fee. Both recorded in the `commissions` ledger (`base_amount` = astrologer payable, `platform_fee`, `total_charged`).
6. Discounts are absorbed by the astrologer price; the fee is computed on the discounted price.
7. Refunds reverse both components proportionally; a refunded fee is returned to the customer.

**Consequences:** adding a platform-fee line to checkout UI; `Order.platform_fee_total`; fee fields on order items/bookings; astrologer dashboards show "earnings" (price) not gross.

**Affects:** `DATABASE_SCHEMA.md` §5/§7/§9, `WORKFLOWS.md` §4/§9, `BUSINESS_RULES.md` BR-053/BR-077/BR-078, API totals, invoices.

---

### ✅ OD-03 — Chat privacy: **no Super Admin read access at all**

- No admin endpoint, UI, WebSocket capability or attachment path can read conversation content.
- No “support access” feature is built; support relies on what participants choose to share (forwarded screenshots/messages).
- Message bodies are readable only by the two participants; DB access is operational-only and audited at the infrastructure level.
- This is stated plainly in the privacy policy.
- Admin dashboards show conversation **metadata only** (count, last activity timestamp) and never message bodies; even metadata is limited to operational need.

**Affects:** `PERMISSIONS.md` §4.3/§6, `API_DOCUMENTATION.md` §8, `BUSINESS_RULES.md` BR-106, Phase 5 admin scope, privacy policy.

### ✅ OD-10 — Brand name & logo: **Kundali Connect**

The public brand name is Kundali Connect and the supplied logo is used in the public header and footer. Ujjain remains the platform's geographic and spiritual focus.

**Affects:** public branding, site settings, payment checkout labels.

---

## Non-blocking (recommendations adopted unless overridden)

### OD-04 — GST & invoicing
Recommendation: prices GST-inclusive; product `gst_rate` default 5%, services 18%; invoice PDF with GSTIN from settings; tax summary report. Confirm with the business's CA before launch.

### OD-05 — WhatsApp provider
Recommendation: **Meta WhatsApp Cloud API** (no per-message markup, official templates) behind a `WhatsAppProvider` interface; fallback provider (AiSensy/Twilio) can be swapped without touching business code. Requires business verification + template approval.

### OD-06 — Astrologer onboarding
Recommendation: admin-created accounts with invite email in v1 (matches "Manage astrologer accounts: Super Admin only"). Self-application with approval is a later addition.

### OD-07 — Shipping & carriers
Recommendation: self-shipped from Ujjain with manual AWB entry + tracking URL; carrier adapter interface ready for Shiprocket/Delhivery sync in Phase 6 if volume justifies. Flat ₹79, free above ₹1,499, India-only, serviceable pincode list editable in settings.

### OD-08 — Consultation delivery
Recommendation: no built-in video. Astrologer pastes a meeting link (Meet/Zoom/WhatsApp call) or uploads a PDF report. Mode is fixed per service offering.

### OD-09 — SEO rendering strategy for the Vite SPA
Recommendation: build-time prerender of public routes (home, about, remedies, consultation, pooja, shop, product, blog, legal) via a Vite prerender plugin fed by a build-time API snapshot, plus server-generated sitemap/JSON-LD. If catalogue churn makes rebuilds impractical, add a self-hosted prerender service for bots in Phase 6. Decision affects only delivery, not the API.

### OD-11 — Trust content
Recommendation: launch with **no** customer-count/rating claims until real data exists; display testimonials only with recorded consent. The PDF mock's "10,000+ happy customers / 4.9★" must not be copied. If the business has historical data, enter it in admin with a source note.

### OD-12 — Hindi content
Recommendation: English UI in v1; Hindi content fields supported (Devanagari fonts loaded). Full Hindi UI is a later phase.

### OD-13 — Account deletion
Recommendation: anonymisation, not hard delete (statutory financial retention). Document in the privacy policy.

### OD-14 — Email provider
Recommendation: Amazon SES (cheap, reliable) or Postmark for deliverability; configurable SMTP in dev. Requires domain verification + SPF/DKIM before Phase 6.

---

## Decision log (answered)

| ID | Decision | Date | By |
|---|---|---|---|
| — | Stack: Django/DRF + React/Vite per master prompt | 2026-12-05 | client prompt |
| — | RBAC: 3 roles, shared product management, private chat | 2026-12-05 | client prompt |
| — | Payments: Razorpay | 2026-12-05 | client prompt |
| — | Design palette & typography direction | 2026-12-05 | client prompt + PDF |
| OD-01 | Pooja services/bookings shared by Super Admin and astrologers (C) | 2026-12-05 | client |
| OD-02 | Astrologer-set price + separate platform fee (default 10%) | 2026-12-05 | client |
| OD-03 | No admin access to private chats | 2026-12-05 | client |
