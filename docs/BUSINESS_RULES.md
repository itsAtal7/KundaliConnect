# BUSINESS RULES — Astro Platform

Every rule has an ID used by tests and the progress checklist. Values marked *(config)* are stored in `PlatformSetting` and editable by Super Admin; defaults below.

---

## 1. Identity & accounts — BR-010

- **BR-010** Email is the login identifier; unique, case-insensitive. Phone is unique when present and stored E.164 (`+91` default).
- **BR-011** A user has exactly one role in v1. Role changes are admin-only and audited.
- **BR-012** Customers must verify email before booking, paying or messaging. They may browse, add to cart and submit contact enquiries before verification.
- **BR-013** Guest checkout is allowed; an order is always linked to a `User` record (created silently with `is_email_verified=false`), and the customer can claim it by verifying that email/phone.
- **BR-014** Suspended accounts cannot log in; existing sessions die at next refresh; public astrologer profiles disappear from listings.
- **BR-015** Passwords: min 10 chars, Django validators, Argon2; reset tokens single-use, 30 min; password change invalidates other sessions.
- **BR-016** Deleting an account is a soft anonymisation (name/email/phone pseudonymised) because orders and payments must be retained; private chat and kundali data are purged/redacted.

---

## 2. Astrologers — BR-020

- **BR-020** Astrologers are created by Super Admin (invite email) or approved self-application (OD-06). `verification_status` starts `PENDING`; only `VERIFIED` astrologers appear in the public directory and can receive bookings.
- **BR-021** Each astrologer sets weekly availability (IST) per mode; slots are generated in the configured grid (15/30/45/60) minus breaks, exceptions and booked slots.
- **BR-022** An astrologer may set an individual commission rate; otherwise the category rule, then the global default applies.
- **BR-023** `is_accepting_bookings=false` hides booking CTAs but keeps the profile public; existing bookings are unaffected.
- **BR-024** Astrologers cannot edit `verification_status`, `commission_rate`, their own user role, or payment records.
- **BR-025** Astrologers share the product catalogue and order/booking visibility per `PERMISSIONS.md`; this does not extend to money mutation or others' conversations.

---

## 3. Consultation slots & bookings — BR-030

- **BR-030** A booking is created as `PENDING_PAYMENT` with a **15-minute** *(config)* slot hold. Unpaid holds expire automatically (beat every 60 s).
- **BR-031** If payment is captured after the hold expired and the slot is gone, the payment is automatically refunded and the customer offered rebooking; an alert is raised for admin.
- **BR-032** Double booking is impossible: partial unique index on `(astrologer, starts_at)` where status ∈ {HELD, BOOKED}. Losers receive 409 `BOOKING_SLOT_UNAVAILABLE`.
- **BR-033** All times display in IST; storage is UTC. Slot boundaries align to the astrologer's grid; no bookings less than **2 hours** *(config)* in the future or more than **60 days** *(config)* ahead.
- **BR-034** Birth time is required unless the customer explicitly marks "time unknown"; the flag is shown to the astrologer and reflected in preparation instructions.
- **BR-035** Only the listed Kundali fields are collected. Gender is optional and used only when the consultation type requires it. Current location is optional.
- **BR-036** Birth details and questions are encrypted at rest and returned only to the owning customer and the assigned astrologer (or audited admin access).
- **BR-037** Rescheduling: customer may reschedule up to **24 h** *(config)* before start, max 2 times; the old slot is released, the booking moves to `RESCHEDULED` then `CONFIRMED` on the new slot.
- **BR-038** Cancellation by customer ≥ 24 h before start → full refund. < 24 h → no automatic refund; admin discretion. Astrologer cancellation → full refund + priority rebooking.
- **BR-039** Report-mode consultations are completed when the PDF is uploaded; the file is private and downloadable via expiring signed link.
- **BR-040** No-show by customer: booking `NO_SHOW`, no refund unless the astrologer agrees (admin records goodwill refund).
- **BR-041** A booking's `astrologer_price_snapshot`, `platform_fee_snapshot`, `total_amount`, mode, category and service title never change after creation.
- **BR-042** Internal astrologer notes are never exposed to customers.

---

## 4. Pooja services & bookings — BR-045

- **BR-045** Pooja bookings require payment before confirmation; preferred date is a request, confirmed date is set by the operator (muhurat-dependent).
- **BR-046** Sankalp details are collected only as required by tradition (devotee name, gotra, birth details if provided) and treated as private.
- **BR-047** Cancellation before scheduling → full refund. After the ritual begins → no refund; proof of performance is the record.
- **BR-048** Proof/updates are published by authorized staff only, are customer-visible, and are stored as private media with signed access.
- **BR-049** Copy must describe traditional practices, never guaranteed outcomes, cures or specific results. The service-level disclaimer is mandatory.
- **BR-050** Pooja services and bookings are **shared**: Super Admin and astrologers can create/edit/delete any pooja service and operate any pooja booking (dates, assignment, proof, status). Ownership is recorded for reporting only; refunds and fee rules remain Super Admin only (OD-01 = C).

---

## 5. Cart, pricing & tax — BR-052

- **BR-052** Cart prices are advisory. At checkout the server recomputes using current product price; if anything changed (price, availability, stock), the request fails with 409 `CART_CHANGED` and the UI shows a diff to accept.
- **BR-053** `grand_total = subtotal − discount_total + platform_fee_total + shipping_total`. The platform fee is charged **on top** of the astrologer price and shown as its own line at cart, checkout, booking and invoice (OD-02). GST is **included** in listed prices in v1 and displayed as a component (`tax_total`), rate per product (`gst_rate`, default 5%).
- **BR-054** All money is INR, `Decimal(12,2)`, rounded half-up at the line level then summed; frontend-sent totals are ignored/rejected.
- **BR-055** Quantity per line: 1–99; duplicate adds merge; unavailable or soft-deleted products are removed from cart with a message.
- **BR-056** Guest cart merges into the customer cart on login (sum quantities, cap at 99, drop unavailable items).
- **BR-057** Discount price must be less than price; if `discount_price` is null, price applies. Percentages are display-only computations from the two values.

---

## 6. Orders, stock & shipping — BR-060

- **BR-060** Stock is reserved at checkout and committed on payment capture; released on failure/expiry/cancel. Overselling is prevented by row locks and DB constraints.
- **BR-061** Order items snapshot name, SKU, slug, astrologer unit price, quantity, line total, platform fee, image, owner, GST rate. Later catalogue edits never alter history.
- **BR-062** Orders cannot be edited after placement. Changes happen through cancellation/return + a new order.
- **BR-063** Shipping: flat **₹79** *(config)*; free above **₹1,499** *(config)*. Delivery estimate shown is business-day based, excludes Sundays and listed holidays.
- **BR-064** Shipping is India-only in v1. Serviceable pincodes come from a configurable list; unserviceable pincodes block checkout with a clear message.
- **BR-065** Order status may only move forward through the allowed transitions; every transition stores history and notifies the customer.
- **BR-066** Tracking: carrier + AWB + URL are required to move to `SHIPPED`; customers see the same data in their dashboard and on the confirmation page.
- **BR-067** Cancellation is automatic (full refund) while status ∈ {PENDING_PAYMENT, CONFIRMED, PROCESSING} and within **24 h** *(config)*; after `PACKED` it becomes a return request.
- **BR-068** Returns accepted within **7 days** *(config)* of delivery for unused, sealed products (hygiene-sensitive items excluded and labelled on the product page). Refund after inspection; shipping refund only for damaged/wrong items.
- **BR-069** Damaged/wrong item: photo evidence required; replacement or full refund including shipping, no restocking deduction.
- **BR-070** Shared visibility rule: all astrologers can see all orders/bookings and their statuses, but only Super Admin can change amounts, refund, or reassign ownership. Order notifications may go to all astrologers (shared fulfilment).

---

## 7. Payments & commissions — BR-072

- **BR-072** Razorpay is the only online gateway in v1. Cash-on-delivery is disabled by default (`cod_enabled=false`); if enabled it is admin-only setting and applies to products only (never consultations/pooja).
- **BR-073** Payment amount always comes from the payable record in the DB; signature verified; gateway status re-fetched after signature check.
- **BR-074** Every payment attempt has a unique `Idempotency-Key`; webhook events are idempotent by `event_id`; fulfilment functions are idempotent.
- **BR-075** A payable has at most one successful payment. Duplicate captures are refunded or ignored with an alert.
- **BR-076** Refunds go to the original instrument via the gateway only. Manual/offline refunds are recorded with a reference and admin audit.
- **BR-077** **Pricing:** the astrologer sets `price` (optional `discount_price`); the platform adds a fee on top: fee rule resolution astrologer override → category rule → global default (**10%**, configurable; PERCENT or FLAT INR). Customer pays `price (after discount) + platform fee`; the astrologer is owed the discounted price; the platform keeps the fee. All components are snapshotted.
- **BR-078** Fee/payable ledger rows become `PAYABLE` after delivery + return window (products) or `COMPLETED` (services); refunds reverse both components proportionally. Payouts are manual, tracked by settlement reference.
- **BR-079** Platform never stores card numbers, CVV, UPI PINs or bank credentials; only gateway identifiers and method labels.

---

## 8. Reviews & social proof — BR-085

- **BR-085** Logged-in customers may submit one product review and one astrologer review per target; a product review may additionally be tied to a delivered order item as verified-purchase feedback.
- **BR-086** Product and astrologer reviews are moderated by astrologers or the Super Admin (PENDING → APPROVED/REJECTED). Only approved reviews are shown publicly.
- **BR-087** Ratings aggregate only from approved reviews; with 0 reviews, the UI shows "No reviews yet" — never a default star rating.
- **BR-088** Testimonials require explicit `consent_reference`; unconsented or invented quotes are never published.
- **BR-089** Trust statistics (customers served, rating average, years) display only when set from real records; null values hide the block entirely.

---

## 9. Legal, disclaimers & content — BR-095

- **BR-095** The site-wide disclaimer is always visible in the footer and on the Disclaimer page: astrology/spiritual practices are for guidance, reflection and religious purposes; not medical, legal, financial or psychological advice; outcomes cannot be guaranteed.
- **BR-096** Checkout and booking require an explicit acknowledgment checkbox of the relevant policy + disclaimer.
- **BR-097** The six legal pages are admin-editable but require `reviewed_by_legal=true` before publish; publishing records version + effective date. Legal review is a **launch blocker** (owner action).
- **BR-098** Health-adjacent claims are prohibited in product/pooja copy ("cures", "guarantees", "removes disease"). Admin copy review checklist applies.
- **BR-099** Consent language for WhatsApp/email communication is captured at registration/checkout; transactional messages are sent regardless, marketing only with opt-in.

---

## 10. Privacy & data handling — BR-105

- **BR-105** Kundali details and consultation questions are encrypted at rest and excluded from logs, analytics, exports and error reports.
- **BR-106** Chat is private between customer and assigned astrologer. **Super Admin has no read access of any kind** — no API endpoint, dashboard view, WebSocket capability or support-access feature can read message bodies or attachments (OD-03 = no access). Admin views show aggregate conversation counts only.
- **BR-107** Customer records are visible to astrologers only in the minimal scope needed for shared orders/bookings (name, contact, shipping city/state, order contents) — never birth details of unassigned bookings.
- **BR-108** Data retention: financial records 8 years (statutory), chat 3 years after last activity, kundali data 3 years, marketing leads 2 years, backups 30 days. Deletion requests anonymise personal fields while preserving statutory records.
- **BR-109** All privileged admin/astrologer mutations produce audit entries; audit logs are append-only.
- **BR-110** No PII in URLs (no email/phone query strings), no PII in client-side analytics events, and no third-party analytics scripts on checkout/payment pages.

---

## 11. Notifications — BR-115

- **BR-115** Transactional notifications (verification, booking, payment, shipping) are always sent; marketing messages only with opt-in.
- **BR-116** WhatsApp requires an approved template and a valid E.164 number; missing/invalid numbers fall back to email + in-app, with the failure recorded.
- **BR-117** Notifications never contain birth details, questions, payment instrument data or full addresses (city + pincode only in WhatsApp).
- **BR-118** Chat notifications go only to conversation participants.

---

## 12. Operational & content rules — BR-120

- **BR-120** Product ownership (`owner_id`) is recorded for payout/reporting only; it never restricts editing. Ownership changes are audited.
- **BR-121** Soft-deleted products vanish from the shop but remain resolvable for order history and analytics.
- **BR-122** Ujjain Specials is a curated flag (`is_ujjain_special`) independent of category; curation ordering is admin-controlled.
- **BR-123** Homepage sections, offer cards, trust stats and contact details are editable content, not hardcoded strings.
- **BR-124** FAQ entries, blog seeds and policy drafts ship as drafts, not published content.
- **BR-125** Maintenance mode shows a branded page for all routes except admin and health checks.
- **BR-126** Every list view has defined loading, empty and error states; empty catalogue states must invite action, not show broken layouts.
- **BR-127** Slugs are unique and immutable once published; changes create a 301 redirect record.
- **BR-128** All times shown as IST with an explicit timezone label on booking/confirmation screens.
- **BR-129** Currency displayed as `₹1,499` (Indian grouping), decimals hidden when whole.
- **BR-130** No dark patterns: no pre-checked consent, no forced account creation for browsing, no fake urgency counters.
