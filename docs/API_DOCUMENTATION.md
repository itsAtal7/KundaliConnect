# API DOCUMENTATION — `/api/v1/`

Base URL: `https://<host>/api/v1` · Auth: `Authorization: Bearer <access_jwt>` · Content: `application/json` (multipart for uploads) · Time: ISO-8601 UTC (`2026-01-15T09:30:00Z`), display timezone `Asia/Kolkata` · Money: decimal strings (`"1499.00"`), currency `INR`.

---

## 1. Conventions

### 1.1 Response envelope

Success:

```json
{ "success": true, "message": "Product created successfully.", "data": { } }
```

Success with pagination:

```json
{
  "success": true,
  "message": "OK",
  "data": [ ],
  "meta": { "page": 1, "page_size": 20, "total_items": 134, "total_pages": 7 }
}
```

Error:

```json
{
  "success": false,
  "message": "Please correct the highlighted fields.",
  "errors": { "price": ["Price must be greater than zero."] },
  "code": "VALIDATION_ERROR",
  "request_id": "0f9c…"
}
```

Rules:
- `errors` is present only for field-level validation (HTTP 400).
- `code` is a stable machine string (`VALIDATION_ERROR`, `AUTH_REQUIRED`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `RATE_LIMITED`, `PAYMENT_FAILED`, `BOOKING_SLOT_UNAVAILABLE`, `GATEWAY_ERROR`, `SERVER_ERROR`).
- Dates: `DATE` = `YYYY-MM-DD`, `TIME` = `HH:MM`, `DATETIME` = ISO-8601 UTC.
- IDs are UUID strings.
- Unknown query params are ignored; invalid values return 400.

### 1.2 Status codes

| Code | Use |
|---|---|
| 200 | read/update success |
| 201 | created (with `Location` header for resources) |
| 202 | accepted async work (e.g. bulk export) |
| 204 | deleted / no content |
| 400 | validation |
| 401 | missing/expired token |
| 403 | role/object permission denied |
| 404 | not found **or** hidden from this actor |
| 409 | conflict (`BOOKING_SLOT_UNAVAILABLE`, duplicate SKU, stale cart) |
| 422 | business rule violation (e.g. cancel window passed) |
| 429 | rate limited (`Retry-After`) |
| 502 | gateway error |

### 1.3 Pagination, filtering, sorting

- `?page=1&page_size=20` (max 100). `meta` as above.
- Filters are explicit per endpoint (documented below); free-text via `?q=`.
- Sorting: `?ordering=price,-created_at` (allowlist per endpoint).
- Sparse fields: `?fields=id,name,price` (catalogue only).

### 1.4 Rate limits

| Scope | Limit |
|---|---|
| Anonymous general | 60 req/min/IP |
| Authenticated general | 300 req/min/user |
| `POST /auth/login` | 5/min per IP+email |
| `POST /auth/register`, `/auth/password-reset` | 3/hour per IP |
| `POST /contact-enquiries` | 5/hour per IP |
| Uploads | 30/hour/user |
| Webhooks | exempt (signature-verified) |

Headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`.

### 1.5 Idempotency

Mutating payment/checkout/booking endpoints accept `Idempotency-Key: <uuid>`. Replays return the original response (stored 24 h). Razorpay webhooks are idempotent by `event_id`.

---

## 2. Authentication — `/auth`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register/` | public | `{full_name, email, password, phone, marketing_opt_in?}` → creates CUSTOMER, sends verification email |
| POST | `/auth/verify-email/` | public | `{token}` → verifies |
| POST | `/auth/resend-verification/` | public | `{email}` (rate-limited, always 200) |
| POST | `/auth/login/` | public | `{email, password}` → `{access, user}` + `Set-Cookie: refresh_token` |
| POST | `/auth/refresh/` | cookie | rotates refresh, returns new `access` |
| POST | `/auth/logout/` | bearer | blacklists refresh, clears cookie |
| GET | `/auth/me/` | bearer | current user + role + profile summary |
| PATCH | `/auth/me/` | bearer | name, phone, preferences |
| POST | `/auth/change-password/` | bearer | `{current_password, new_password}` |
| POST | `/auth/password-reset/request/` | public | `{email}` (always 200) |
| POST | `/auth/password-reset/confirm/` | public | `{token, new_password}` |

`login` response:

```json
{
  "success": true,
  "message": "Logged in successfully.",
  "data": {
    "access": "eyJ…",
    "expires_in": 900,
    "user": { "id": "…", "full_name": "…", "email": "…", "role": "CUSTOMER", "is_email_verified": true }
  }
}
```

Login failures always return the same message (`Invalid email or password.`) — no account enumeration. Suspended accounts receive 403 `ACCOUNT_SUSPENDED`.

---

## 3. Profiles & addresses

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/customers/profile/` | customer | profile + birth details (own, decrypted on request only) |
| PATCH | `/customers/profile/` | customer | partial update |
| GET/POST | `/addresses/` | customer | list/create |
| GET/PATCH/DELETE | `/addresses/{id}/` | customer | own only (404 otherwise) |
| POST | `/addresses/{id}/set-default/` | customer | |

Astrologers:

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/astrologers/` | public | filters: `category`, `language`, `mode`, `q`, `ordering=rating_avg,-experience_years`; returns public profile only |
| GET | `/astrologers/{slug}/` | public | profile, services, availability preview, approved reviews |
| GET | `/astrologers/profile/` | astrologer | own full profile |
| PATCH | `/astrologers/profile/` | astrologer | display fields only (not verification/commission) |
| GET/POST | `/astrologers/availability/` | astrologer | weekly rules |
| PATCH/DELETE | `/astrologers/availability/{id}/` | astrologer | own |
| GET/POST | `/astrologers/exceptions/` | astrologer | date-specific blocks |
| GET | `/astrologers/{slug}/slots/?date=2026-01-20&service=<uuid>&mode=VIDEO` | public | available slots in IST |
| GET | `/astrologers/me/dashboard/` | astrologer | overview counters |

Admin (astrologer management):

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/admin/astrologers/` | admin | filters: `verification_status`, `q` |
| POST | `/admin/astrologers/` | admin | create astrologer user + profile (sends invite) |
| PATCH | `/admin/astrologers/{id}/` | admin | verification, commission_rate, suspension |
| POST | `/admin/astrologers/{id}/verify/` | admin | audited |
| POST | `/admin/astrologers/{id}/suspend/` | admin | audited |

Super Admin portal (SPA `/admin/*` at the web root; API paths under `/api/v1/`):

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/admin/users/` | admin | all accounts; filters `role`, `q`, `is_active` |
| POST | `/admin/users/` | admin | create a customer or admin account; audited |
| GET | `/admin/users/{id}/` | admin | one account |
| POST | `/admin/users/{id}/suspend/` | admin | audited; self-suspend is refused |
| POST | `/admin/users/{id}/activate/` | admin | audited |
| GET | `/admin/astrologer-profiles/` | admin | directory; filters `verification_status`, `q` |
| GET | `/admin/astrologer-profiles/{id}/` | admin | one profile |
| POST | `/admin/astrologer-profiles/{id}/verify/` | admin | audited |
| GET/PATCH | `/settings/admin/` | astrologer/admin | PATCH is audited; astrologers may update public contact fields only |

Django admin moved to `/django-admin/` so the SPA can own `/admin/*`.

---

## 4. Consultations

Catalogue:

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/consultation-categories/` | public | active, ordered |
| GET | `/consultations/` | public | services: filters `category`, `astrologer`, `mode`, price range, `ordering` |
| GET | `/consultations/{slug}/` | public | service detail |
| POST | `/consultations/` | astrologer/admin | create service (`astrologer` defaults to self for astrologers) |
| PATCH/DELETE | `/consultations/{id}/` | astrologer (own) / admin | soft delete |

Booking:

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/bookings/` | customer (verified) | create `PENDING_PAYMENT` booking + hold slot; body below |
| GET | `/bookings/` | customer/astrologer/admin | scoped: own / assigned+shared / all. Filters `status`, `from`, `to`, `mode` |
| GET | `/bookings/{id}/` | participant | includes kundali summary for owner/assigned |
| POST | `/bookings/{id}/cancel/` | customer(own, window) / astrologer(assigned) / admin | `{reason}` → refund per BR-038 |
| POST | `/bookings/{id}/reschedule/` | customer(own, window) / astrologer(assigned) / admin | `{new_slot_id, reason}` → releases old slot, passes through `RESCHEDULED` to `CONFIRMED`; max 2 (BR-037) |
| POST | `/bookings/{id}/status/` | astrologer(assigned)/admin | `{status, note}` allowlist transitions |
| POST | `/bookings/{id}/report/` | astrologer(assigned)/admin | multipart `file` PDF ≤10 MB, report-mode only → private storage, `COMPLETED`, customer notified |
| GET | `/bookings/{id}/report/` | owner customer / assigned astrologer / admin, or `?token=` signed link | PDF stream; `Cache-Control: private, no-store`; token valid 1 h |
| POST | `/bookings/{id}/meeting-link/` | astrologer(assigned)/admin | `{meeting_link}` |
| GET | `/bookings/{id}/kundali/` | owner customer / assigned astrologer / admin (audited) | decrypted detail; `Cache-Control: no-store` |

Create booking request:

```json
{
  "service_id": "uuid",
  "slot_id": "uuid",
  "birth_details": {
    "full_name": "Asha Verma",
    "date_of_birth": "1994-07-12",
    "time_of_birth": "06:45",
    "birth_time_unknown": false,
    "birth_place": "Ujjain, Madhya Pradesh, India",
    "current_location": "Pune, Maharashtra",
    "gender": "FEMALE"
  },
  "questions": "Career direction after July 2026; marriage timing.",
  "contact": { "name": "Asha Verma", "email": "asha@example.com", "whatsapp": "+919876543210" }
}
```

Response includes `booking_number`, `starts_at`, `status: "PENDING_PAYMENT"`, `astrologer_price`, `platform_fee`, `total_amount`, `payment` intent block, and `hold_expires_at` (15 min). Conflicts: 409 `BOOKING_SLOT_UNAVAILABLE`.

---

## 5. Pooja

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/pooja-categories/` | public | |
| GET | `/pooja-services/` | public | filters `category`, `is_ujjain_special`, `q`, `ordering` (`price`, `-price`, `name`, `sort_order`); staff can pass `manage=1` to include inactive services |
| GET | `/pooja-services/{slug}/` | public | full contract + images + disclaimer; staff can pass `manage=1` to view inactive services |
| POST | `/pooja-services/` | astrologer/admin | create (shared management, OD-01=C) |
| PATCH/DELETE | `/pooja-services/{slug}/` | astrologer/admin | edit/soft-delete **any** service; staff UIs at `/admin/pooja` and `/astrologer/pooja` |
| POST | `/pooja-bookings/` | customer (verified) | `{service_id, preferred_date, sankalp_details, birth_details?, contact, special_instructions, policy_acknowledged}` → PENDING_PAYMENT + payment intent |
| GET | `/pooja-bookings/` | scoped | customer own / astrologer all (shared) / admin all |
| GET | `/pooja-bookings/{id}/` | participant | detail + updates + proof |
| POST | `/pooja-bookings/{id}/cancel/` | customer (own, before `POOJA_CANCEL_HOURS`) / astrologer/admin (any) | `{reason}` |
| POST | `/pooja-bookings/{id}/status/` | astrologer/admin | `{status, note, confirmed_date?, venue?}` (any booking); `SCHEDULED` requires `confirmed_date` |
| POST | `/pooja-bookings/{id}/updates/` | astrologer/admin | multipart: `{title, note}` + optional `proof` file (JPG/PNG/WebP/MP4/PDF, ≤25 MB) and optional `status` → publishes a customer-visible update |
| GET | `/pooja-bookings/{id}/updates/{update_id}/proof/` | participant or signed token | private proof download |
| POST | `/pooja-bookings/{id}/assign/` | astrologer/admin | `{astrologer_id}` (any booking) |

`pooja-booking.updates` are visible to the owning customer only; proof files are stored in private media and served through short-lived signed URLs (`POOJA_PROOF_TOKEN_TTL_SECONDS`).

---

## 6. Catalogue, cart, orders

### 6.1 Products

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/categories/` | public | tree or flat (`?tree=true`); includes `is_ujjain_special` |
| POST/PATCH/DELETE | `/categories/`, `/categories/{slug}/` | astrologer/admin | manage categories; DELETE hides a category from customers |
| GET | `/products/` | public | filters: `category`, `min_price`, `max_price`, `in_stock`, `is_featured`, `is_ujjain_special`, `q`, `ordering` (`price`,`-created_at`,`popularity`,`rating`); astrologer/admin may add `include_inactive=true` to list hidden products too |
| GET | `/products/{slug}/` | public | gallery, tabs content, approved reviews, review summary, related |
| GET | `/products/{slug}/reviews/` | public | approved only; `summary` with average, count and star breakdown |
| POST | `/products/{slug}/reviews/` | customer | `{order_item_id, rating, title?, body}`; delivered order only; one review per item; starts `PENDING` |
| POST | `/products/` | astrologer/admin | full product payload |
| PATCH | `/products/{id}/` | astrologer/admin | any product (shared) |
| DELETE | `/products/{id}/` | astrologer/admin | soft delete |
| POST | `/products/{slug}/images/` | astrologer/admin | multipart `image` (JPG/PNG/WebP, 5 MB) or JSON `image_url`; `alt_text`, `is_primary` |
| DELETE | `/products/{slug}/images/{image_id}/` | astrologer/admin | |
| PATCH | `/products/{slug}/stock/` | astrologer/admin | `{stock_quantity}` audited |
| GET | `/admin/reviews/` | astrologer/admin | moderation queue; filters `status`, `product` |
| POST | `/admin/reviews/{id}/moderate/` | astrologer/admin | `{status: APPROVED|REJECTED, note?}`; recomputes the product rating |

Product create:

```json
{
  "name": "5 Mukhi Rudraksha Mala",
  "category_id": "uuid",
  "sku": "RUD-5M-108",
  "short_description": "108-bead five-mukhi Rudraksha mala.",
  "description": "<p>…</p>",
  "material": "Rudraksha, cotton thread",
  "size_text": "108 beads, 8 mm",
  "weight_grams": "48.00",
  "usage_instructions": "…",
  "traditional_significance": "…",
  "whats_included": "Mala, care card, pouch",
  "price": "1499.00",
  "discount_price": "1299.00",
  "platform_fee_override": null,
  "gst_rate": "5.00",
  "stock_quantity": 25,
  "is_active": true,
  "is_ujjain_special": false,
  "is_featured": true
}
```

### 6.2 Cart

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/cart/` | public (token) / customer | items, live prices, stock warnings, totals estimate |
| POST | `/cart/items/` | public/customer | `{product_id, quantity}`; 409 if insufficient stock; merges duplicates |
| PATCH | `/cart/items/{id}/` | same | `{quantity}` (0 removes) |
| DELETE | `/cart/items/{id}/` | same | |
| POST | `/cart/merge/` | customer | `{cart_token}` on login |
| DELETE | `/cart/` | same | clear |

Guest cart: `X-Cart-Token` returned on first mutation; store in `localStorage`.

### 6.3 Checkout & orders

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/orders/checkout/` | customer or guest | `{address_id | shipping_address, contact, customer_note?, payment_method:"RAZORPAY"}` + `Idempotency-Key` → order `PENDING_PAYMENT` + payment intent; server recomputes totals |
| GET | `/orders/` | customer | own orders; filters `status`, `payment_status`, date range |
| GET | `/orders/{order_number}/` | owner / admin | items (with `can_review`, `review_status`), shipment, refunds, timeline, `invoice_available` |
| POST | `/orders/{order_number}/cancel/` | owner (window) / admin | `{reason}` |
| POST | `/orders/{order_number}/return/` | owner (window) | `{reason}` |
| GET | `/orders/{order_number}/invoice/` | owner / admin | PDF invoice; 422 `PAYMENT_REQUIRED` until payment is captured |
| GET | `/admin/orders/` | astrologer/admin | shared list; filters incl. `q` by order no / phone / email |
| POST | `/admin/orders/{order_number}/status/` | astrologer/admin | `{status, note}` |
| POST | `/admin/orders/{order_number}/shipment/` | astrologer/admin | `{carrier, awb, tracking_url, expected_delivery}` |
| GET | `/track-order/?order_number=UJ-2026-000123&contact=+9198…` | public | rate-limited; returns status + shipment only |

Checkout total rules: item prices (astrologer price) and platform fee computed from DB, shipping from rules, GST component computed, `grand_total = subtotal − discount + platform_fee_total + shipping_total` server-authoritative; any client-sent totals are rejected (400 if they disagree by > ₹0.01 — protects against stale carts). Response includes a `breakdown` array so the SPA can render the platform fee as its own line.

---

## 7. Payments

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/payments/{id}/verify/` | payer | `{razorpay_order_id, razorpay_payment_id, razorpay_signature}` → verifies HMAC + gateway status, fulfils payable |
| GET | `/payments/` | customer (own) / astrologer (all, status only) / admin | filters `status`, `purpose`, date |
| GET | `/payments/{id}/` | payer/admin/astrologer (status only) | never returns signature or instrument data |
| POST | `/payments/{id}/retry/` | payer | creates a new payment intent if payable still pending |
| POST | `/webhooks/razorpay/` | public | `X-Razorpay-Signature` verified; event idempotency; 200 always after processing |
| GET | `/admin/refunds/` | admin | refund ledger; filters `status`, `payment` |
| POST | `/admin/refunds/` | admin | `{payment_id, amount?, reason, manual?}`; `amount` defaults to the full refundable balance |
| GET | `/admin/refunds/reconciliation/` | admin | captured/refunded/net totals plus mismatch lists |

Refunds: the gateway refund is sent before any local state changes. A full refund sets `Payment.REFUNDED`, `Order.payment_status=REFUNDED`, moves the order to `REFUNDED` (unless it was cancelled) and reverses `ORDER_ITEM` commissions. When Razorpay keys are absent an admin can record a `MANUAL` refund (`manual: true`), which is labelled as a bank transfer in the ledger.

Webhook handling: verify signature over raw body → store `payment_webhook_events(event_id UNIQUE)` → dispatch by `event` (`payment.captured`, `payment.failed`, `refund.processed`) → idempotent fulfilment → 200. Invalid signature → 400 and alert log.

Payment methods: payments run through Razorpay Standard Checkout, which offers **UPI** (UPI Intent on mobile web, automatic dynamic QR on desktop), cards, net banking and wallets. Per NPCI, UPI Collect was deprecated on 28 February 2026; Razorpay's Standard Checkout handles the Intent/QR switch automatically, so no separate UPI integration code is required. `Payment.method` stores the gateway-reported instrument (for example `upi`); no card or UPI credentials are ever stored.

---

## 8. Chat & notifications

### 8.1 Chat REST

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/conversations/` | participant | own only; `unread`, `last_message` |
| GET | `/conversations/{id}/` | participant | metadata + participants |
| GET | `/conversations/{id}/messages/?before=<ts>&limit=50` | participant | cursor pagination, oldest-to-newest |
| POST | `/conversations/{id}/messages/` | participant | `{body?, attachment_id?}`; ≤4000 chars; updates unread counters; emits WS event |
| POST | `/conversations/{id}/read/` | participant | `{message_id}` or `{up_to: ts}` → read receipts |
| POST | `/conversations/{id}/attachments/` | participant | multipart; returns `media_id` for message |
| POST | `/chat/ws-ticket/` | participant | `{conversation_id}` → `{ticket, expires_in:30, ws_url}` |
| GET | `/conversations/{id}/messages/{mid}/attachment/` | participant | 302 to 10-min signed URL |
| — | *(no admin chat endpoint exists)* | — | Per OD-03, Super Admin cannot read conversations, messages or attachments |

Non-participant access always yields 404 (existence hiding). Super Admin has no read path at all (OD-03); admin dashboards expose conversation counts only, never bodies.

### 8.2 WebSocket

`wss://<host>/ws/chat/{conversation_id}/?ticket=<ticket>`

Handshake: ticket validated (single-use, 30 s, bound to user+conversation) → membership → `{"type":"ready","conversation_id":"…","unread":0}`.
Rejections: invalid/expired ticket → close `4401`; not a participant → `4403`; locked conversation → `4409`.

Client → server:

```json
{ "type": "message.send", "client_id": "c-1", "body": "Namaste", "attachment_id": null }
{ "type": "typing", "is_typing": true }
{ "type": "message.read", "message_id": "uuid" }
{ "type": "ping" }
```

Server → client:

```json
{ "type": "message.created", "message": { "id": "…", "sender_id": "…", "body": "Namaste", "created_at": "…", "client_id": "c-1" } }
{ "type": "message.read", "message_id": "…", "user_id": "…", "read_at": "…" }
{ "type": "presence", "user_id": "…", "status": "online" }
{ "type": "typing", "user_id": "…", "is_typing": true }
{ "type": "error", "code": "MESSAGE_TOO_LONG", "detail": "…" }
{ "type": "pong" }
```

Server is authoritative: it persists first, then broadcasts; `client_id` supports optimistic UI de-duplication. Reconnect: fresh ticket, then `GET …/messages/?after=<last_seen>` to backfill.

### 8.3 Notifications

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/notifications/?unread=true&page=` | bearer | own only |
| GET | `/notifications/unread-count/` | bearer | badge number |
| PATCH | `/notifications/{id}/read/` | bearer | own only |
| POST | `/notifications/read-all/` | bearer | |
| GET/PATCH | `/notification-preferences/` | bearer | email/whatsapp toggles (transactional always on) |

### 8.4 Dashboards

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/dashboard/admin/` | Super Admin | KPIs for orders, consultations, pooja, payments, catalogue, reviews, enquiries, conversation counts and recent audit entries |
| GET | `/dashboard/astrologer/` | astrologer/admin | own consultations and messages, shared orders and pooja, catalogue counts, pending reviews |
| GET | `/dashboard/customer/` | customer | own orders, consultations, pooja, payments, messages, notifications and addresses |

Dashboards return aggregates and at most eight recent rows per section, so a page load stays a fixed number of queries. Conversation data is counts only — never message bodies (OD-03).

---

## 9. Reviews

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET/POST | `/products/{slug}/reviews/` | public GET; customer POST | Approved reviews are public; any logged-in customer may submit once per product. Supplying an order item marks a delivered purchase as verified. |
| GET/POST | `/astrologers/{slug}/reviews/` | public GET; customer POST | Approved reviews are public; any logged-in customer may submit once per astrologer. |
| GET | `/admin/reviews/?status=PENDING` | astrologer/admin | Product review moderation queue |
| POST | `/admin/reviews/{id}/moderate/` | astrologer/admin | `{status: "APPROVED"|"REJECTED", note?}` → recompute product rating |
| GET | `/astrologer/reviews/?status=PENDING` | astrologer/admin | Astrologer review moderation queue |
| POST | `/astrologer/reviews/{id}/moderate/` | astrologer/admin | `{status: "APPROVED"|"REJECTED", note?}` → recompute astrologer rating |

---

## 10. Content, blog, FAQ, contact, settings

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/homepage/` | public | sections + featured products + curated testimonials + trust stats (only real, non-null) |
| GET | `/blogs/` | public | published posts only; filter `category` (`ASTROLOGY`, `UJJAIN`, `POOJA`, `PRODUCTS`) |
| GET | `/blogs/{slug}/` | public | article, meta fields and up to 3 related posts; drafts 404 |
| POST/PATCH/DELETE | `/admin/blogs/`, `/admin/blogs/{id}/` | admin | create/update/publish; slug derived from the title when omitted; audited |
| GET | `/faqs/` | public | grouped |
| POST | `/contact-enquiries/` | public | `{name, phone, email, purpose, message}`; honeypot + rate limit |
| GET | `/legal-pages/{slug}/` | public | published version |
| GET | `/settings/public/` | public | site name, contact, socials, WhatsApp number, shipping rules summary, trust stats |
| GET | `/search/?q=rudraksha&type=all` | public | grouped results (products, pooja, blog) with counts |
| GET | `/sitemap.xml`, `/robots.txt` | public | generated |
| GET | `/healthz`, `/readyz` | public | infra |

Admin content endpoints: `/admin/blogs/`, `/admin/faqs/`, `/admin/legal-pages/`, `/admin/testimonials/`, `/admin/contact-enquiries/`, `/settings/admin/`, `/admin/audit-logs/`. Public content: `/testimonials/`, `/blogs/`, `/faqs/`, `/legal-pages/`. SEO: `/sitemap.xml` and `/robots.txt` are served by the backend through nginx. Homepage headline and intro are editable by the Super Admin in `/settings/admin/` (fields `hero_title`, `hero_subtitle`).

---

## 11. Dashboards

| Method | Path | Auth | Returns |
|---|---|---|---|
| GET | `/admin/dashboard/` | admin | revenue today/7d/30d, orders, bookings, pending payments, low stock, new enquiries, top products |
| GET | `/astrologer/dashboard/` | astrologer | own consultations today/week, shared orders needing action, unread messages, earnings summary |
| GET | `/customer/dashboard/` | customer | upcoming booking, latest order, unread notifications, quick links |

Dashboard payloads are aggregated server-side (no client-side N+1) and cached 60 s (admin) / 30 s (astrologer).

---

## 12. Error catalogue (selected)

| HTTP | code | When |
|---|---|---|
| 400 | `VALIDATION_ERROR` | field validation |
| 401 | `AUTH_REQUIRED` / `TOKEN_EXPIRED` | missing/expired access token |
| 403 | `PERMISSION_DENIED` | role/object failure |
| 403 | `ACCOUNT_SUSPENDED` | inactive user |
| 404 | `NOT_FOUND` | missing **or** out of scope |
| 409 | `BOOKING_SLOT_UNAVAILABLE` | slot taken/held |
| 409 | `DUPLICATE_RESOURCE` | SKU/slug/email conflict |
| 409 | `CART_CHANGED` | price/stock changed at checkout |
| 422 | `CANCEL_WINDOW_CLOSED` | past cancellation window |
| 422 | `PAYMENT_ALREADY_COMPLETED` | double fulfilment attempt |
| 422 | `INSUFFICIENT_STOCK` | stock < requested |
| 429 | `RATE_LIMITED` | throttle |
| 502 | `GATEWAY_ERROR` | Razorpay/WhatsApp failure |

---

## 13. Versioning & deprecation

- Path versioning (`/api/v1/`). Breaking changes ship at `/api/v2/`.
- Additive fields are non-breaking; clients must ignore unknown fields.
- Deprecated endpoints return `Deprecation` and `Sunset` headers for at least one release cycle.
- OpenAPI schema generated at `/api/v1/schema/` (drf-spectacular); this document remains the human contract and is updated in the same PR as any endpoint change.
