# DATABASE SCHEMA — Astro Platform

PostgreSQL 16 · Django 5 ORM · UUID primary keys for business entities · `Decimal(12,2)` for money · all timestamps `TIMESTAMPTZ` (UTC storage, IST presentation).

Conventions:
- Every table: `id` (UUIDv4, PK), `created_at`, `updated_at`. Soft-delete via `deleted_at` only where history demands it (`Product`, `PoojaService`).
- Human-facing numbers (`order_number`, `booking_number`, `payment_number`) are separate, sequential, prefixed, unique.
- Snapshots (`*_snapshot`) are immutable copies taken at transaction time; they never join back to live catalogue rows.
- `on_delete`: `PROTECT` for financial records, `SET_NULL` for references that must survive deletion, `CASCADE` only for owned children (images, messages, cart items).

---

## 1. Entity relationship overview

```mermaid
erDiagram
  USER ||--o| ASTROLOGER_PROFILE : has
  USER ||--o| CUSTOMER_PROFILE : has
  USER ||--o{ ADDRESS : owns
  USER ||--o{ NOTIFICATION : receives
  USER ||--o{ AUDIT_LOG : performs

  ASTROLOGER_PROFILE ||--o{ ASTROLOGER_AVAILABILITY : sets
  ASTROLOGER_PROFILE ||--o{ ASTROLOGER_EXCEPTION : blocks
  ASTROLOGER_PROFILE ||--o{ CONSULTATION_SERVICE : offers

  CONSULTATION_CATEGORY ||--o{ CONSULTATION_SERVICE : classifies
  CONSULTATION_SERVICE ||--o{ CONSULTATION_BOOKING : booked_as
  USER ||--o{ CONSULTATION_BOOKING : places
  CONSULTATION_BOOKING ||--|| KUNDALI_DETAIL : contains
  CONSULTATION_BOOKING ||--o{ CONSULTATION_SLOT : occupies
  CONSULTATION_BOOKING ||--o| CONVERSATION : opens

  POOJA_CATEGORY ||--o{ POOJA_SERVICE : classifies
  POOJA_SERVICE ||--o{ POOJA_BOOKING : booked_as
  POOJA_BOOKING ||--o{ POOJA_BOOKING_UPDATE : has
  POOJA_BOOKING ||--o{ MEDIA_ASSET : proof

  PRODUCT_CATEGORY ||--o{ PRODUCT : classifies
  PRODUCT ||--o{ PRODUCT_IMAGE : has
  PRODUCT ||--o{ REVIEW : receives
  PRODUCT ||--o{ CART_ITEM : added
  PRODUCT ||--o{ ORDER_ITEM : sold_as

  CART ||--o{ CART_ITEM : contains
  USER ||--o{ CART : owns

  USER ||--o{ ORDER : places
  ORDER ||--o{ ORDER_ITEM : contains
  ORDER ||--o| SHIPMENT : ships
  ORDER ||--o{ ORDER_STATUS_HISTORY : logs

  PAYMENT }o--|| USER : paid_by
  PAYMENT ||--o{ REFUND : refunded
  PAYMENT ||--o| ORDER : settles
  PAYMENT ||--o| CONSULTATION_BOOKING : settles
  PAYMENT ||--o| POOJA_BOOKING : settles
  PAYMENT ||--o{ COMMISSION : generates

  USER ||--o{ CONVERSATION : customer_side
  ASTROLOGER_PROFILE ||--o{ CONVERSATION : astrologer_side
  CONVERSATION ||--o{ MESSAGE : contains

  BLOG_CATEGORY ||--o{ BLOG_POST : groups
  BLOG_POST }o--o{ BLOG_TAG : tagged
  CONTACT_ENQUIRY }o--|| USER : optional
```

---

## 2. Accounts & profiles (`accounts`)

### `users`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| email | CITEXT UNIQUE NOT NULL | login identifier, stored lowercase |
| phone | VARCHAR(16) UNIQUE NULL | E.164 (`+91XXXXXXXXXX`), required for customers at booking time |
| full_name | VARCHAR(150) | |
| password | VARCHAR(128) | Argon2 hash |
| role | ENUM(`SUPER_ADMIN`,`ASTROLOGER`,`CUSTOMER`) DEFAULT CUSTOMER | indexed |
| is_active | BOOL DEFAULT true | suspension flag |
| is_email_verified | BOOL DEFAULT false | |
| is_phone_verified | BOOL DEFAULT false | phase 2+ |
| last_login_at | TIMESTAMPTZ NULL | |
| preferred_language | CHAR(2) DEFAULT 'en' | |
| marketing_opt_in | BOOL DEFAULT false | |
| created_at / updated_at | TIMESTAMPTZ | |

Indexes: `email`, `phone`, `(role, is_active)`.

### `customer_profiles` (1:1 `user`)
`user_id FK UNIQUE`, `date_of_birth DATE NULL`, `birth_time TIME NULL`, `birth_place VARCHAR(150) NULL`, `gender ENUM(NULL,'FEMALE','MALE','OTHER') NULL`, `notes TEXT NULL`, `default_address_id FK NULL`.

### `addresses`
`user FK`, `label ENUM(HOME,WORK,OTHER)`, `recipient_name`, `phone`, `line1`, `line2 NULL`, `landmark NULL`, `city`, `state`, `pincode CHAR(6)`, `country DEFAULT 'IN'`, `is_default BOOL`. Constraint: one default per user (partial unique index on `user_id WHERE is_default`).

### `astrologer_profiles` (1:1 `user`)
`user_id FK UNIQUE`, `display_name`, `slug UNIQUE`, `photo FK media NULL`, `bio TEXT`, `experience_years SMALLINT CHECK >= 0`, `languages VARCHAR[]` (e.g. `{hi,en}`), `specialisations VARCHAR[]`, `consultation_modes VARCHAR[]` ∈ {VIDEO,PHONE,REPORT}, `verification_status ENUM(PENDING,VERIFIED,SUSPENDED)`, `is_accepting_bookings BOOL DEFAULT true`, `platform_fee_override JSONB NULL` (`{fee_type, value}`; overrides category/global rule), `rating_avg NUMERIC(3,2) NULL`, `rating_count INT DEFAULT 0`, `timezone DEFAULT 'Asia/Kolkata'`, `public_email NULL`, `whatsapp NULL`.

### `astrologer_availability`
`astrologer FK`, `weekday SMALLINT 0..6` (Mon=0), `start_time TIME`, `end_time TIME`, `slot_minutes SMALLINT ∈ {15,30,45,60}`, `mode ENUM(VIDEO,PHONE,REPORT)`, `is_active BOOL`. Check `start_time < end_time`. Unique `(astrologer, weekday, start_time, mode)`.

### `astrologer_exceptions`
`astrologer FK`, `date DATE`, `is_unavailable BOOL`, `start_time/end_time NULL` (null = whole day), `reason VARCHAR(200)`. Unique `(astrologer, date, start_time)`.

### `auth_tokens` (email verification / password reset)
`user FK`, `purpose ENUM(EMAIL_VERIFY,PASSWORD_RESET)`, `token_hash CHAR(64) UNIQUE`, `expires_at`, `used_at NULL`.

---

## 3. Consultations (`consultations`, `astrologers`)

### `consultation_categories`
`name`, `slug UNIQUE`, `short_description`, `description TEXT`, `icon VARCHAR(50)`, `sort_order`, `is_active`. Seed: General Kundali Reading, Career & Profession, Marriage & Relationships, Education, Finance & Business, Dosha / Planetary Analysis.

### `consultation_services`
An astrologer's bookable offering for a category.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| astrologer_id | FK astrologer_profiles | |
| category_id | FK consultation_categories | |
| title | VARCHAR(150) | e.g. "45-min Career Reading" |
| slug | VARCHAR(170) | unique per astrologer |
| description | TEXT | |
| mode | ENUM(VIDEO, PHONE, REPORT) | |
| duration_minutes | SMALLINT | 20–120 |
| price | NUMERIC(12,2) CHECK > 0 | **astrologer's price** (payout basis); platform fee added at booking |
| currency | CHAR(3) DEFAULT 'INR' | |
| preparation_instructions | TEXT | shown on confirmation |
| is_active | BOOL DEFAULT true | |
| deleted_at | TIMESTAMPTZ NULL | |

Unique `(astrologer, slug)`. Index `(category, is_active)`, `(astrologer, is_active)`.

### `consultation_slots`
Materialised bookable instants (generated on demand from availability, persisted to guarantee uniqueness).

`id UUID`, `astrologer FK`, `service FK`, `starts_at TIMESTAMPTZ`, `ends_at TIMESTAMPTZ`, `status ENUM(AVAILABLE,HELD,BOOKED,BLOCKED)`, `booking FK NULL`, `held_until TIMESTAMPTZ NULL`, `created_at`.

Constraints:
- `UNIQUE (astrologer_id, starts_at)` — **partial** `WHERE status IN ('HELD','BOOKED')` → prevents double booking.
- `CHECK (ends_at > starts_at)`.

Index `(astrologer_id, starts_at, status)` for slot listing.

### `consultation_bookings`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| booking_number | VARCHAR(20) UNIQUE | `CONS-2026-000123` |
| customer_id | FK users (role CUSTOMER) | |
| astrologer_id | FK astrologer_profiles | |
| service_id | FK consultation_services (PROTECT) | |
| category_name_snapshot | VARCHAR(150) | |
| service_title_snapshot | VARCHAR(150) | |
| mode | ENUM(VIDEO,PHONE,REPORT) | |
| starts_at / ends_at | TIMESTAMPTZ | UTC |
| timezone | VARCHAR(40) DEFAULT 'Asia/Kolkata' | for display |
| astrologer_price_snapshot | NUMERIC(12,2) | amount owed to the astrologer |
| platform_fee_snapshot | NUMERIC(12,2) | fee added on top (from `commission_rules`) |
| total_amount | NUMERIC(12,2) | `astrologer_price + platform_fee` — authoritative charge |
| currency | CHAR(3) | |
| status | ENUM(PENDING_PAYMENT, CONFIRMED, IN_PROGRESS, COMPLETED, CANCELLED, RESCHEDULED, NO_SHOW, REFUNDED) | indexed |
| payment_id | FK payments NULL | |
| contact_name | VARCHAR(150) | |
| contact_email | CITEXT | |
| contact_whatsapp | VARCHAR(16) | |
| meeting_link | URL NULL | set by astrologer/admin |
| report_file | VARCHAR (FileField) NULL | report-mode PDF in private storage (Phase 2; media_assets FK may replace it later) |
| astrologer_notes | TEXT NULL | **internal only** |
| preparation_instructions_snapshot | TEXT | |
| cancel_reason | TEXT NULL | |
| cancelled_by | FK users NULL | |
| cancelled_at | TIMESTAMPTZ NULL | |
| completed_at | TIMESTAMPTZ NULL | |
| reminder_sent_at | TIMESTAMPTZ NULL | |
| created_at / updated_at | TIMESTAMPTZ | |

Indexes: `(customer_id, created_at DESC)`, `(astrologer_id, starts_at)`, `(status, starts_at)`.
Business: `PENDING_PAYMENT` bookings older than the hold window are auto-cancelled (BR-030).

### `kundali_details` (1:1 booking; encrypted)

| Column | Type | Notes |
|---|---|---|
| booking_id | FK UNIQUE, CASCADE | |
| full_name | VARBINARY/TEXT (encrypted) | |
| date_of_birth | DATE | |
| time_of_birth | TIME NULL | null when unknown |
| birth_time_unknown | BOOL DEFAULT false | |
| birth_place | VARCHAR(200) (encrypted) | city, state, country as entered |
| latitude/longitude | NUMERIC NULL | optional, if geocoded |
| current_location | VARCHAR(200) NULL (encrypted) | optional |
| gender | ENUM NULL | optional, only if needed |
| consultation_questions | TEXT (encrypted) | |
| extra_answers | JSONB | category-specific Q&A |
| created_at / updated_at | | |

Encryption: AES-GCM/Fernet at the application layer (`common/encryption.py`); keys from `FERNET_KEY`/`FERNET_KEY_PREVIOUS`. List endpoints never serialize these fields; detail access is owner + assigned astrologer (+ audited support access).

### `booking_reschedules`
`booking FK`, `from_start TIMESTAMPTZ`, `to_start TIMESTAMPTZ`, `requested_by FK user`, `reason TEXT`, `created_at`.

---

## 4. Pooja (`pooja`)

### `pooja_categories`
`name`, `slug UNIQUE`, `description`, `image FK media NULL`, `sort_order`, `is_active`.

Seed: Graha Shanti, Navagraha Pooja, Mahamrityunjaya Jaap, Rudrabhishek, Shiv Pooja, Mangal Remedies, Rahu/Ketu Remedies, Personalised Anushthan.

### `pooja_services`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| category_id | FK | |
| name | VARCHAR(180) | |
| slug | UNIQUE | |
| what_it_is | TEXT | "what is it?" |
| traditional_significance | TEXT | |
| suitable_for | TEXT | "who traditionally considers this" |
| inclusions | JSONB | list of items included |
| performed_at | VARCHAR(200) | temple / location |
| duration_text | VARCHAR(100) | e.g. "1 day, ~3 hours" |
| price | NUMERIC(12,2) | **astrologer price** (payout basis) |
| discount_price | NUMERIC(12,2) NULL | discount absorbed by astrologer price |
| what_customer_receives | TEXT | prasad, video, photos, report |
| proof_policy | TEXT | how updates/proof are delivered |
| images | M2M media_assets (through `pooja_service_images`) | |
| is_active | BOOL | |
| is_ujjain_special | BOOL DEFAULT false | |
| sort_order | INT | |
| disclaimer | TEXT | traditional-practice wording |
| owner_id | FK users NULL | created_by; recordkeeping only — **never restricts editing (OD-01)** |
| created_by / updated_by | FK users NULL | audit |
| deleted_at | TIMESTAMPTZ NULL | soft delete |

Indexes: `slug`, `(category_id, is_active)`, `(is_ujjain_special)`.

### `pooja_bookings`

`booking_number UNIQUE (POOJA-2026-000123)`, `customer_id`, `service_id PROTECT`, `service_name_snapshot`, `category_name_snapshot`, `astrologer_price_snapshot NUMERIC(12,2)`, `platform_fee_snapshot NUMERIC(12,2)`, `total_amount NUMERIC(12,2)`, `preferred_date DATE`, `confirmed_date DATE NULL`, `venue VARCHAR(200)`, `sankalp_details JSONB` (devotee name, gotra, birth details if provided — encrypted blob for the birth part), `contact_name`, `contact_whatsapp`, `contact_email`, `special_instructions TEXT`, `status ENUM(PENDING_PAYMENT, CONFIRMED, SCHEDULED, IN_PROGRESS, COMPLETED, CANCELLED, REFUNDED)`, `payment_id`, `assigned_astrologer_id NULL`, `completed_at`, `cancel_reason`, timestamps.

Indexes: `(customer_id, created_at DESC)`, `(status, preferred_date)`, `(assigned_astrologer_id)`.

### `pooja_booking_updates`
`booking FK`, `status_snapshot`, `title VARCHAR(150)`, `note TEXT`, `media` M2M `media_assets` (through `pooja_update_media`), `is_visible_to_customer BOOL DEFAULT true`, `created_by FK users`, `created_at`. Index `(booking_id, created_at DESC)`.

---

## 5. Catalogue (`products`, `categories`)

### `product_categories`
`name`, `slug UNIQUE`, `parent_id FK self NULL`, `description`, `image FK media NULL`, `sort_order`, `is_active`, `is_ujjain_special BOOL DEFAULT false`, `seo_title`, `seo_description`. Index `(parent_id, sort_order)`.

Seed roots: Charms & Spiritual Accessories, Rudraksha, Yantra, Pooja Essentials, Ujjain Spiritual Products, Gifts, Other Sacred Items.

### `products`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| sku | VARCHAR(40) UNIQUE | |
| name | VARCHAR(200) | |
| slug | VARCHAR(220) UNIQUE | |
| category_id | FK PROTECT | |
| owner_id | FK users NULL | recordkeeping; **never restricts access** |
| short_description | VARCHAR(300) | |
| description | TEXT | sanitised HTML |
| material | VARCHAR(200) | |
| size_text | VARCHAR(100) | |
| weight_grams | NUMERIC(8,2) NULL | |
| usage_instructions | TEXT | how to use/wear |
| traditional_significance | TEXT | |
| whats_included | TEXT | |
| shipping_info | TEXT | overrides default if set |
| return_policy_override | TEXT NULL | |
| price | NUMERIC(12,2) CHECK >= 0 | **astrologer price** (payout basis), shown to customer |
| discount_price | NUMERIC(12,2) NULL | CHECK discount < price; absorbs astrologer payout |
| platform_fee_override | JSONB NULL | optional per-product `{fee_type, value}`; default from `commission_rules` |
| gst_rate | NUMERIC(5,2) DEFAULT 5.00 | tax component display |
| stock_quantity | INT CHECK >= 0 | available stock |
| reserved_quantity | INT CHECK >= 0 | held by pending orders |
| low_stock_threshold | INT DEFAULT 5 | |
| track_inventory | BOOL DEFAULT true | |
| is_active | BOOL DEFAULT true | manual availability |
| is_ujjain_special | BOOL DEFAULT false | |
| is_featured | BOOL DEFAULT false | home "Featured Products" |
| featured_rank | SMALLINT DEFAULT 0 | |
| rating_avg | NUMERIC(3,2) NULL | real reviews only |
| rating_count | INT DEFAULT 0 | |
| sold_count | INT DEFAULT 0 | |
| seo_title / seo_description | VARCHAR | |
| deleted_at | TIMESTAMPTZ NULL | soft delete |
| created_by / updated_by | FK users NULL | audit |

Indexes: `slug`, `(category_id, is_active, deleted_at)`, `(is_featured, featured_rank)`, `(is_ujjain_special)`, GIN trigram on `name` + `short_description`.
Constraint: `available_stock = stock_quantity - reserved_quantity >= 0` enforced in service + check.

### `product_images`
`product FK CASCADE`, `media FK media_assets PROTECT`, `alt_text VARCHAR(200)`, `sort_order`, `is_primary BOOL`. Partial unique `(product_id) WHERE is_primary`.

### `media_assets`
`id UUID`, `storage_key VARCHAR(500) UNIQUE` (S3 key), `url VARCHAR(500)` (public/CDN or null for private), `visibility ENUM(PUBLIC,PRIVATE)`, `kind ENUM(IMAGE,VIDEO,DOCUMENT)`, `mime_type`, `size_bytes`, `width/height INT NULL`, `checksum_sha256`, `uploaded_by FK users NULL`, `created_at`. Index `(kind, visibility)`.

---

## 6. Cart (`cart`)

### `carts`
`id UUID`, `user_id FK NULL`, `session_key VARCHAR(64) NULL`, `currency DEFAULT 'INR'`, `updated_at`. Constraint: exactly one of user/session non-null; unique `user_id`; unique `session_key`. Merged into the user's cart on login (BR-056).

### `cart_items`
`cart FK CASCADE`, `product FK PROTECT`, `quantity INT CHECK 1..99`, `added_price_snapshot NUMERIC(12,2)`, `created_at`. Unique `(cart, product)`.

Cart prices are **advisory**; checkout recomputes from the product row and shows any change (BR-052).

---

## 7. Orders & shipping (`orders`, `shipping`)

### `orders`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| order_number | VARCHAR(20) UNIQUE | `UJ-2026-000123` |
| customer_id | FK users PROTECT | |
| contact_email / contact_phone | | snapshot |
| status | ENUM(PENDING_PAYMENT, CONFIRMED, PROCESSING, PACKED, SHIPPED, DELIVERED, CANCELLED, RETURN_REQUESTED, RETURNED, REFUNDED) | indexed |
| payment_status | ENUM(UNPAID, PAID, PARTIALLY_REFUNDED, REFUNDED, FAILED) | indexed |
| subtotal | NUMERIC(12,2) | sum of item line totals |
| discount_total | NUMERIC(12,2) DEFAULT 0 | |
| shipping_total | NUMERIC(12,2) DEFAULT 0 | |
| platform_fee_total | NUMERIC(12,2) DEFAULT 0 | separate line charged on top of item prices |
| tax_total | NUMERIC(12,2) DEFAULT 0 | included component |
| grand_total | NUMERIC(12,2) | `subtotal − discount + platform_fee_total + shipping_total` — **authoritative amount** |
| currency | CHAR(3) | |
| shipping_address_snapshot | JSONB | immutable |
| billing_address_snapshot | JSONB NULL | |
| customer_note | TEXT NULL | |
| internal_note | TEXT NULL | never exposed |
| placed_at | TIMESTAMPTZ NULL | set on payment success |
| cancelled_at / cancel_reason | | |
| created_at / updated_at | | |

Indexes: `order_number`, `(customer_id, created_at DESC)`, `(status, created_at)`, `(payment_status)`.

### `order_items`

`order FK CASCADE`, `product_id FK SET_NULL NULL`, `product_name_snapshot`, `sku_snapshot`, `product_slug_snapshot`, `unit_price_snapshot NUMERIC(12,2)` (astrologer price after discount), `quantity INT`, `line_total NUMERIC(12,2)`, `platform_fee_snapshot NUMERIC(12,2)`, `owner_user_id_snapshot UUID NULL`, `owner_name_snapshot VARCHAR(150)`, `gst_rate_snapshot NUMERIC(5,2)`, `image_url_snapshot VARCHAR(500)`. Index `(order_id)`.

Line total excludes the platform fee, which is summed into `Order.platform_fee_total` and shown separately at checkout. Commission/payable rows reference these snapshots.

### `order_status_history`
`order FK`, `from_status`, `to_status`, `note TEXT`, `changed_by FK users NULL`, `created_at`. Index `(order_id, created_at)`.

### `shipments`
`order FK UNIQUE` (one active shipment v1), `carrier VARCHAR(80)`, `awb VARCHAR(60) NULL`, `tracking_url VARCHAR(500) NULL`, `status ENUM(PENDING, DISPATCHED, IN_TRANSIT, OUT_FOR_DELIVERY, DELIVERED, FAILED, RTO)`, `shipped_at`, `delivered_at`, `expected_delivery DATE NULL`, `weight_grams`, `events JSONB`, `created_by FK`, timestamps. Index `(status)`.

---

## 8. Payments & refunds (`payments`)

### `payments`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| payment_number | VARCHAR(24) UNIQUE | `PAY-2026-000456` |
| user_id | FK PROTECT | payer |
| purpose | ENUM(ORDER, CONSULTATION, POOJA) | |
| order_id / consultation_booking_id / pooja_booking_id | FK NULL | exactly one non-null (CHECK) |
| amount | NUMERIC(12,2) CHECK > 0 | from payable record |
| currency | CHAR(3) | |
| gateway | ENUM(RAZORPAY, MANUAL) DEFAULT RAZORPAY | |
| gateway_order_id | VARCHAR(100) NULL UNIQUE | rzp order id |
| gateway_payment_id | VARCHAR(100) NULL UNIQUE | rzp payment id |
| gateway_signature | VARCHAR(255) NULL | never exposed |
| method | VARCHAR(40) NULL | upi/card/netbanking |
| status | ENUM(CREATED, PENDING, PAID, FAILED, CANCELLED, REFUNDED, PARTIALLY_REFUNDED) | indexed |
| idempotency_key | VARCHAR(80) UNIQUE | client-supplied UUID per attempt |
| failure_code / failure_reason | | |
| verified_at | TIMESTAMPTZ NULL | signature verified |
| raw_response | JSONB | redacted, no instrument data |
| created_at / updated_at | | |

Constraints: `CHECK (num_nonnulls(order_id, consultation_booking_id, pooja_booking_id) = 1)`; unique partial indexes ensure at most one PAID payment per payable.

### `payment_webhook_events`
`event_id VARCHAR(120) UNIQUE`, `event_type`, `gateway_order_id`, `payload_hash`, `processed_at`, `status ENUM(RECEIVED, PROCESSED, IGNORED, FAILED)`, `error TEXT`, `created_at`. Idempotency backbone.

### `refunds`
`payment FK`, `refund_number UNIQUE`, `amount NUMERIC(12,2)`, `reason TEXT`, `gateway_refund_id VARCHAR(100) UNIQUE NULL`, `status ENUM(REQUESTED, PROCESSING, PROCESSED, FAILED)`, `initiated_by FK users`, `processed_at`, timestamps. Sum of refunds ≤ payment.amount (service + DB check).

---

## 9. Platform fees & astrologer payables (`commissions`)

Fee is added **on top** of the astrologer price (OD-02), so this ledger records two numbers: what the customer paid in fees (platform revenue) and what the astrologer is owed (price).

### `commission_rules` (platform-fee rules)
`scope ENUM(GLOBAL, ASTROLOGER, CATEGORY)`, `scope_id UUID NULL`, `fee_type ENUM(PERCENT, FLAT)`, `value NUMERIC(10,2)` (percent 0–100 or flat INR), `effective_from DATE`, `effective_to DATE NULL`, `created_by`. Only one active rule per scope (partial unique). Resolution order: astrologer → category → global. Global default 10%.

### `commissions` (fee + payable ledger)
`id UUID`, `astrologer_id FK PROTECT`, `source_type ENUM(ORDER_ITEM, CONSULTATION, POOJA)`, `order_item_id / consultation_booking_id / pooja_booking_id NULL`, `astrologer_price NUMERIC(12,2)` (payable to astrologer), `platform_fee NUMERIC(12,2)` (platform revenue), `total_charged NUMERIC(12,2)`, `fee_rule_snapshot JSONB`, `status ENUM(PENDING, PAYABLE, PAID, VOID, REVERSED)`, `settlement_id FK NULL`, `earned_at TIMESTAMPTZ`, timestamps. Unique `(source_type, source_id)`. Index `(astrologer_id, status, earned_at)`.

### `commission_settlements` (astrologer payout batches)
`settlement_number UNIQUE`, `astrologer FK`, `period_start DATE`, `period_end DATE`, `total_astrologer_payable`, `total_platform_fee`, `status ENUM(DRAFT, APPROVED, PAID)`, `reference VARCHAR(100) NULL` (UPI/bank ref), `paid_at`, `created_by`, timestamps.

---

## 10. Reviews (`reviews`)

### `reviews`
`id UUID`, `user_id FK`, `product_id FK NULL`, `consultation_booking_id FK NULL`, `pooja_booking_id FK NULL`, `rating SMALLINT CHECK 1..5`, `title VARCHAR(150)`, `body TEXT`, `is_verified_purchase BOOL`, `status ENUM(PENDING, APPROVED, REJECTED, HIDDEN)`, `moderated_by FK NULL`, `moderated_at`, `created_at`. Constraint exactly one target non-null; unique `(user, product)` and `(consultation_booking_id)`/`(pooja_booking_id)`. Index `(product_id, status, created_at DESC)`.

Aggregates (`rating_avg`, `rating_count`) recomputed in a task on moderation transitions.

### `testimonials` (homepage quotes)
`customer_name`, `city NULL`, `quote TEXT`, `rating NULL`, `consent_reference VARCHAR(200)` (how consent was obtained), `is_published BOOL DEFAULT false`, `sort_order`, `created_by`. **Never auto-generated; publish requires a consent reference (BR-088).**

---

## 11. Chat (`chat`)

### `conversations`
`id UUID`, `customer_id FK`, `astrologer_id FK`, `consultation_booking_id FK NULL`, `subject VARCHAR(200)`, `last_message_at TIMESTAMPTZ NULL`, `customer_unread_count INT DEFAULT 0`, `astrologer_unread_count INT DEFAULT 0`, `is_locked BOOL DEFAULT false`, timestamps. Unique `(customer_id, astrologer_id, consultation_booking_id)`; index `(customer_id, last_message_at DESC)`, `(astrologer_id, last_message_at DESC)`.

### `messages`
`id UUID`, `conversation FK CASCADE`, `sender_id FK`, `body TEXT` (sanitised, ≤ 4000 chars), `attachment FK media_assets NULL` (PRIVATE), `message_type ENUM(TEXT, ATTACHMENT, SYSTEM)`, `read_at TIMESTAMPTZ NULL`, `delivered_at NULL`, `created_at`. Index `(conversation_id, created_at)`. No soft delete of financial/system messages; user delete = `deleted_by_sender BOOL` (body retained for the counterpart, hidden for sender).

### `chat_ws_tickets`
`ticket_hash CHAR(64) UNIQUE`, `user FK`, `conversation FK`, `expires_at` (30 s), `used_at`. Single-use, prevents token-in-URL.

### `conversation_presence`
Redis key `presence:user:<uuid>` with 60 s TTL (not a table).

---

## 12. Notifications (`notifications`)

### `notifications`
`id UUID`, `user_id FK`, `type VARCHAR(60)` (e.g. `order.confirmed`, `booking.new_message`), `title`, `body`, `data JSONB` (links/ids, no PII beyond ids), `channels_sent VARCHAR[]`, `is_read BOOL`, `read_at`, `created_at`. Index `(user_id, is_read, created_at DESC)`.

### `notification_deliveries`
`notification FK`, `channel ENUM(IN_APP, EMAIL, WHATSAPP)`, `status ENUM(QUEUED, SENT, FAILED, SKIPPED)`, `provider_id`, `error`, `attempts`, `sent_at`. Index `(status, attempts)`.

### `email_templates` / `whatsapp_templates`
`key UNIQUE` (e.g. `booking_confirmed`), `subject`, `body_html`/`body_text` (Django template syntax), `whatsapp_template_name`, `language`, `is_active`, `updated_by`.

---

## 13. Content (`blog`, `content`, `contact`)

### `blog_categories`
`name`, `slug UNIQUE`, `description`, `sort_order`, `is_active`.

### `blog_tags`
`name`, `slug UNIQUE`.

### `blog_posts`
`id UUID`, `author_id FK users`, `category_id FK`, `title`, `slug UNIQUE`, `excerpt VARCHAR(400)`, `cover_image FK media NULL`, `content TEXT` (sanitised HTML), `content_format ENUM(HTML,MARKDOWN)`, `status ENUM(DRAFT,SCHEDULED,PUBLISHED,ARCHIVED)`, `published_at NULL`, `read_minutes SMALLINT`, `view_count INT`, `seo_title/seo_description/canonical_url`, `created_at/updated_at`. Index `(status, published_at DESC)`, `(category_id, status)`.

`blog_post_tags` (M2M through).

### `faqs`
`id`, `group ENUM(CONSULTATION, POOJA, PRODUCTS, GENERAL)`, `question VARCHAR(300)`, `answer TEXT`, `sort_order`, `is_published`, `updated_by`.

### `legal_pages`
`slug UNIQUE` (privacy-policy, terms, shipping-policy, cancellation-refund, consultation-policy, disclaimer), `title`, `content TEXT`, `version VARCHAR(20)`, `effective_date DATE`, `reviewed_by_legal BOOL DEFAULT false`, `updated_by`, timestamps.

### `platform_settings` (singleton row id=1, typed columns + JSONB extras)
`site_name`, `tagline`, `logo FK media`, `support_email`, `support_phone`, `whatsapp_number`, `instagram_url`, `address`, `gstin`, `invoice_prefix`, `default_platform_fee_type ENUM(PERCENT,FLAT)`, `default_platform_fee_value NUMERIC(10,2)`, `shipping_flat_rate`, `free_shipping_threshold`, `cod_enabled BOOL`, `booking_hold_minutes`, `consultation_cancel_hours`, `pooja_cancel_hours`, `return_window_days`, `trust_stats JSONB` (admin-entered real numbers, hidden when null), `maintenance_mode BOOL`, `updated_by`.

### `homepage_sections`
`key ENUM(HERO, OFFERS, WHY_US, WHY_UJJAIN, HOW_IT_WORKS, FEATURED, POOJA, TESTIMONIALS, FINAL_CTA)`, `heading`, `subheading`, `body`, `image FK media`, `cta_label`, `cta_url`, `sort_order`, `is_active`. Lets marketing edit copy without deploys.

### `contact_enquiries`
`id UUID`, `name`, `phone`, `email`, `purpose ENUM(KUNDALI_CONSULTATION, POOJA_ANUSHTHAN, PRODUCT_ENQUIRY, ORDER_SUPPORT, GENERAL)`, `message TEXT`, `status ENUM(NEW, IN_PROGRESS, RESOLVED, SPAM)`, `assigned_to FK NULL`, `response TEXT NULL`, `created_at`, `resolved_at`. Index `(status, created_at DESC)`.

---

## 14. Audit & analytics (`audit`, `analytics`)

### `audit_logs`
`id UUID`, `actor_id FK users NULL` (null = system), `actor_role`, `action VARCHAR(80)` (e.g. `product.update`, `refund.create`, `payment.reverify`), `entity_type`, `entity_id UUID`, `before JSONB NULL`, `after JSONB NULL` (redacted PII), `ip INET`, `user_agent VARCHAR(300)`, `request_id VARCHAR(64)`, `created_at`. Index `(entity_type, entity_id, created_at DESC)`, `(actor_id, created_at DESC)`, `(action, created_at)`.

### `daily_metrics` (materialised by Celery for dashboard charts)
`date DATE PK`, `orders_count`, `gross_revenue`, `consultations_count`, `pooja_bookings_count`, `new_customers`, `refund_amount`, `platform_fee_earned`, `astrologer_payable_accrued`. Regenerated nightly + on demand.

---

## 15. Key integrity rules (summary)

| Rule | Enforcement |
|---|---|
| No double booking | Partial unique index on `consultation_slots(astrologer_id, starts_at) WHERE status IN ('HELD','BOOKED')` + `select_for_update` in service |
| One payment per payable, one paid payment max | CHECK + partial unique indexes |
| Refund total ≤ paid amount | service transaction + `CheckConstraint` on aggregate via trigger-free validation |
| No overselling | stock reservation inside `transaction.atomic()` with `select_for_update()` on products, `stock_quantity - reserved_quantity >= 0` |
| Historical immutability | snapshots on order items, bookings, addresses |
| Chat privacy | conversation membership checks in selector + permission + WS consumer; no global message queryset |
| Roles | `User.role` server-side; every view declares permission classes |
| Money | numeric only; one rounding point (`Decimal.quantize(0.01, ROUND_HALF_UP)`) |
| Soft-deleted products | excluded by default selector; order history unaffected |

---

## 16. Index & performance checklist

- All FKs indexed (Django default) + composite indexes above for list screens.
- `EXPLAIN` review for: shop listing, slot lookup, astrologer consultation list, admin order list, unread notification count, chat thread page.
- Pagination always `LIMIT`-bounded; no unbounded `.all()` in API.
- `prefetch_related` for product images and category trees; `select_related` for FK display names.
- Trigram indexes (`pg_trgm`) for `products.name`, `products.short_description`, `pooja_services.name`, `blog_posts.title`.
- Aggregate counters (`rating_avg`, `unread_count`, `sold_count`) are denormalised deliberately with recompute tasks.

---

## 17. Seed data (fixtures, real content entered via admin later)

- 6 consultation categories, 8 pooja categories, 7 product categories (per PDF).
- 6 legal pages (placeholder text marked `reviewed_by_legal=false`).
- FAQ entries from the PDF question lists.
- Blog categories + the 13 seed topics from the PDF as **drafts** (not published).
- 1 Super Admin from env (`createsuperadmin` command).
- **No fake products, reviews, testimonials, astrologers or trust stats.** Demo fixtures are limited to `test` settings and clearly labelled `demo` in dev scripts.
