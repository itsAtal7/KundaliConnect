# ARCHITECTURE — Astro Platform

> Companion docs: `REQUIREMENTS.md` (what), `DATABASE_SCHEMA.md` (data), `API_DOCUMENTATION.md` (contract), `WORKFLOWS.md` (flows), `PERMISSIONS.md` (access), `DESIGN_SYSTEM.md` (UI).

---

## 1. Architectural summary

A **modular monolith** backend (Django + DRF + Channels) with a **feature-based React SPA**, Redis for cache/queues/channel layer, PostgreSQL as the single source of truth, S3-compatible object storage for media, and Razorpay for payments.

```mermaid
flowchart LR
  subgraph Client
    B[Browser SPA<br/>React + TS + Vite]
    W[WhatsApp float / deep links]
  end

  subgraph Edge
    N[Nginx<br/>TLS, static, gzip/brotli, rate limit]
  end

  subgraph App
    A[ASGI app<br/>Daphne/Uvicorn]
    R[REST /api/v1]
    S[WebSocket /ws]
    C[Celery worker]
    CB[Celery beat]
  end

  subgraph Data
    P[(PostgreSQL 16)]
    RD[(Redis 7<br/>cache + broker + channel layer)]
    M[(S3 / MinIO<br/>media)]
  end

  subgraph External
    RZ[Razorpay]
    SMTP[Email / SES]
    WA[WhatsApp Cloud API]
    SEN[Sentry]
  end

  B -->|HTTPS| N --> A
  A --> R
  A --> S
  R --> P
  S --> RD
  R --> RD
  C --> P
  C --> RD
  R --> M
  A -->|signed URLs| M
  RZ -->|webhook| R
  C --> SMTP
  C --> WA
  A --> SEN
```

**Why a monolith:** one team, one deployable, strong transactional guarantees across payments/stock/bookings, and no distributed-consistency bugs in the money path. Module boundaries (`apps/*`) keep it extractable later.

---

## 2. Decisions (ADR log)

| ID | Decision | Rationale | Consequences |
|---|---|---|---|
| ADR-001 | Django 5.x + DRF, modular monolith | Fast delivery, mature auth/admin/ORM, transactional money path | Enforce module boundaries by review + import-linter later |
| ADR-002 | PostgreSQL 16 only (no Mongo/ES) | Relational integrity for orders/payments; `pg_trgm` + FTS cover search | Search tuning may need review at >50k SKUs |
| ADR-003 | UUIDv4 PKs for business entities | Non-enumerable URLs, safe merges/exports | Slightly larger indexes; sequential numbers kept separately for humans |
| ADR-004 | React 19 + Vite + TS SPA, feature folders | Fixed by master prompt; fast HMR; typed contracts | SEO needs prerender strategy (ADR-010) |
| ADR-005 | TanStack Query for server state, Zustand for UI state | Clear split: cache vs client state; fewer bugs than mixing | Query keys must be centralized (`services/queryKeys.ts`) |
| ADR-006 | JWT (SimpleJWT) access in memory + refresh in httpOnly `Secure` cookie | XSS-resistant refresh storage, no CSRF token for bearer APIs | Need `/auth/refresh` cookie endpoint + CSRF on cookie-based refresh |
| ADR-007 | Razorpay Orders + webhook as source of truth | Amounts from DB, verifiable signatures, idempotent events | Webhook endpoint must be public and rate-limit-exempt but signature-verified |
| ADR-008 | Redis: cache + Celery broker + Channels layer | One dependency, three needs, proven stack | Channel layer must use a separate logical DB to avoid key collisions |
| ADR-009 | Sensitive Kundali data encrypted at rest (Fernet, key in env) + field-level access guards | Birth details are highly personal | Encryption key rotation procedure required (documented in DEPLOYMENT) |
| ADR-010 | SEO via build-time prerender of public marketing routes + server-generated sitemap/JSON-LD | SPA alone cannot rank; master prompt fixes Vite | Product/blog updates need a rebuild or runtime prerender hook — see OD-09 |
| ADR-011 | Money as `Decimal(12,2)`, INR only | Avoid float drift; single-currency v1 | Gateway conversion to paise in one place (`payments/gateway.py`) |
| ADR-012 | Snapshot columns on `OrderItem`, `ConsultationBooking`, `PoojaBooking` | History must survive catalogue edits/deletes | Slight denormalization, intentional |
| ADR-013 | Soft delete for `Product` (`deleted_at`), hard delete only for unused drafts | Orders reference products | Querysets must filter `deleted_at IS NULL` |
| ADR-014 | All business rules live in `services/` + `selectors/`, never in views/serializers | Testability, reuse across REST/WS/tasks/admin | Views stay thin; rule changes are one-file changes |
| ADR-015 | Server-side slot generation with DB partial unique index | Prevents double booking even under race | Slots generated on demand and cached 60 s |

---

## 3. Backend module map

```
backend/
  config/                 # settings (base/dev/prod/test), urls, asgi, wsgi, celery
  apps/
    common/               # base model, UUID pk, timestamps, response envelope, pagination,
                          # exceptions handler, permissions base, validators, phone/IN utils,
                          # encryption utils, audit middleware
    accounts/             # User, profiles, addresses, auth views, tokens, email verification
    astrologers/          # AstrologerProfile, expertise, availability, slot generation
    consultations/        # categories, services, bookings, kundali details, reports, statuses
    pooja/                # categories, services, bookings, updates/proof, assignment
    categories/           # ProductCategory (shared taxonomy helpers)
    products/             # Product, ProductImage, MediaAsset, search, reviews aggregation
    inventory/            # stock service (reserve/release/commit), low-stock reporting
    cart/                 # Cart, CartItem, merge-on-login
    orders/               # Order, OrderItem, status history, shipment, tracking
    payments/             # Payment, Refund, Razorpay gateway adapter, webhooks, reconciliation
    shipping/             # Shipment, carriers, rate rules, tracking sync
    commissions/          # Commission rules + ledger + settlement reports
    chat/                 # Conversation, Message, consumers, presence, attachments
    notifications/        # Notification, templates, channel adapters, Celery tasks
    reviews/              # Review moderation, rating aggregates
    blog/                 # BlogCategory, Tag, Post, publishing
    content/              # FAQ, policies/legal pages, testimonials, platform settings, homepage curation
    contact/              # ContactEnquiry triage
    analytics/            # dashboard aggregates, reports, CSV exports
    audit/                # AuditLog
```

**Layering inside each app:**

```
models.py        → persistence + invariants (constraints, clean())
selectors.py     → read queries (scoped querysets, prefetch, aggregates)  [no writes]
services/        → business operations/transactions (the only place that mutates)
serializers.py   → validation + representation (thin)
views.py/        → HTTP orchestration only
permissions.py   → role + object checks
tasks.py         → Celery jobs (notifications, reconciliation, expiry)
tests/           → test_models / test_services / test_api / test_permissions
```

Cross-app writes go **through services**, never by importing another app's models into a view.

---

## 4. Frontend architecture

```
frontend/src/
  app/            # router, providers (QueryClient, Auth, Theme, Toast), error boundaries
  assets/         # fonts, patterns, icons, static images
  components/     # design-system primitives: Button, Input, Select, Card, Modal, Drawer,
                  # Tabs, Table, Badge, Price, Rating, Skeleton, EmptyState, Pagination,
                  # Breadcrumbs, WhatsAppFloat, Seo (helmet wrapper), Image
  features/
    auth/ astrologers/ consultations/ pooja/ products/ cart/ orders/ payments/
    chat/ notifications/ reviews/ blog/ account/ dashboard/
    admin/{astrologers,customers,products,categories,orders,consultations,
           pooja,payments,commissions,reviews,blog,content,settings,reports}
  layouts/        # PublicLayout, AuthLayout, DashboardLayout (role-aware), AdminLayout
  pages/          # route-level composition only
  hooks/          # useAuth, usePermission, useCart, useDebounce, useMediaQuery, useInfinite…
  services/       # axios client + one module per domain + queryKeys
  store/          # Zustand: auth slice, cart slice, ui slice (persisted where needed)
  schemas/        # Zod schemas shared by forms and API payload types
  types/          # generated/hand-written API types
  utils/          # currency (paise/INR), dates (IST), phone, cn(), formatters
  constants/      # routes, statuses, enums mirrored from backend
  styles/         # tailwind.css, tokens.css, typography.css
```

Rules:
- No `fetch`/axios outside `services/`.
- No business rule (price, tax, stock, slot availability, permission) computed as truth in the client — server values win, UI mirrors them.
- One Zod schema per form, derived types via `z.infer`.
- Route-level code splitting; dashboards lazy-loaded per role.
- Permission-aware UI via `<Can permission="products.write">`; **server remains authoritative**.

---

## 5. Authentication & session design

| Aspect | Design |
|---|---|
| Identity | Email (unique, case-insensitive) + password; phone (E.164, unique when present) collected at registration for WhatsApp |
| Password policy | Django validators (min 10, common-password + similarity + numeric checks), Argon2 hasher |
| Tokens | Access JWT 15 min (memory), refresh JWT 7 days (httpOnly, `Secure`, `SameSite=Lax`, path `/api/v1/auth`) with rotation + blacklist |
| Verification | Signed, expiring email link (48 h); unverified users can browse/cart but not book/pay |
| Reset | Signed token, 30 min, single-use, invalidates other sessions |
| Rate limits | Login 5/min/IP+email, register 3/hour/IP, reset 3/hour/email, OTP-less v1 |
| Roles | `User.role` ∈ {SUPER_ADMIN, ASTROLOGER, CUSTOMER}; DRF default permission `IsAuthenticated` |
| Suspension | `is_active=False` rejects login and invalidates outstanding tokens on next refresh |
| WebSocket auth | Short-lived single-use ticket (30 s) issued by `POST /api/v1/chat/ws-ticket/`; ticket bound to user + conversation; browser never sends JWT in a query string |

---

## 6. Real-time architecture (Channels)

- ASGI served by Daphne/Uvicorn behind Nginx (`/ws/` upgrade proxied, `proxy_read_timeout 300s`).
- Channel layer: `channels_redis` on Redis DB 2 (cache DB 0, Celery DB 1).
- Consumer: `ChatConsumer` at `ws/chat/<conversation_id>/` — validates ticket, then membership (customer == conversation.customer OR astrologer == conversation.astrologer), else closes with 4403.
- Group name `conversation.<uuid>`; joins only after authorization; presence tracked in Redis with 60 s TTL heartbeat.
- Message persistence happens in the consumer via `chat.services.send_message()` (same path as REST), then broadcasts. DB write is authoritative; broadcast is best-effort.
- Read receipts via `POST /messages/{id}/read` and WS event `read`.
- Attachments: uploaded through REST (validated), referenced in WS messages; download URLs are signed and expire in 10 min.
- Scale-out: sticky sessions not required (Redis layer); Nginx upstream can add app replicas.

---

## 7. Async processing

| Task | Trigger | Queue | Retry |
|---|---|---|---|
| `send_notification` (in-app/email/WhatsApp) | domain events | notifications | 3× exponential |
| `expire_booking_holds` | beat every 60 s | maintenance | idempotent |
| `reconcile_payments` | beat every 15 min | payments | 5× |
| `expire_carts` | beat daily | maintenance | — |
| `refresh_rating_aggregates` | review approve/reject | maintenance | 3× |
| `generate_invoice_pdf` | payment captured | documents | 3× |
| `sitemap_rebuild` | content publish | seo | 3× |
| `low_stock_alert` | stock commit | notifications | 1× |

Events are emitted from services after `transaction.on_commit` so notifications never fire for rolled-back work.

---

## 8. Payments architecture

```
checkout(service) →
  payments.services.create_payment_intent(purpose, payable_id, idempotency_key)
    → validates payable ownership + amount from DB + status PENDING_PAYMENT
    → Razorpay order create (amount_paise, receipt, notes{purpose,payable_id})
    → Payment(status=CREATED, gateway_order_id, idempotency_key UNIQUE)
  client opens Razorpay Checkout with returned {key_id, order_id, amount}
  → success handler POST /payments/{id}/verify {razorpay_order_id, payment_id, signature}
      → HMAC verify → capture/verify status via gateway → mark PAID
      → fulfilment service (order confirm / booking confirm + slot book / pooja confirm)
  → webhook POST /webhooks/razorpay (signature header verified)
      → event_id idempotent → same fulfilment service (safe if redirect already ran)
  → failure: mark FAILED, release holds, allow retry (new intent, same payable)
```

Guarantees:
- Amounts only from `Order.grand_total` / `Booking.total_amount` stored in DB.
- `Payment.idempotency_key` unique; webhook `event_id` stored unique.
- Fulfilment functions are idempotent (`if payable.status != PENDING_PAYMENT: return`).
- No card/UPI data ever touches the app (hosted checkout).
- Refunds: `refunds.services.initiate_refund(payment, amount, reason)` → gateway refund → state `REFUNDED`/`PARTIALLY_REFUNDED` → notifications + audit.

---

## 9. Media & storage

- Dev: `MEDIA_ROOT` local disk served by Django/Nginx.
- Prod: S3-compatible bucket (AWS S3 / Cloudflare R2 / MinIO), private by default; public catalogue images delivered via CDN with long cache + hashed filenames.
- Uploads go through the API (not direct browser-to-bucket in v1): validate MIME by sniffing, extension allowlist (jpg/png/webp/pdf), max 5 MB images / 10 MB PDFs, strip EXIF, re-encode to WebP, generate 400/800/1600 widths.
- Chat attachments and consultation reports are **private objects** served only through short-lived signed URLs after a permission check.
- Orphan media cleanup task; media referenced by `MediaAsset` rows.

---

## 10. Caching

| Layer | What | TTL / invalidation |
|---|---|---|
| Redis | Homepage curation, category tree, settings, FAQ list, featured products | 5–15 min, invalidated on model signals |
| Redis | Astrologer slot availability per (astrologer, date) | 60 s |
| Redis | Rate-limit counters | per window |
| HTTP | Static assets hashed | 1 year immutable |
| HTTP | Public GET catalogue responses | `Cache-Control: public, max-age=60, stale-while-revalidate=120` |
| DB | `select_related`/`prefetch_related` everywhere in selectors | — |

Authenticated/personalised responses: `Cache-Control: private, no-store`.

---

## 11. Search & SEO

- Search: `pg_trgm` similarity on name/description + weighted `SearchVector` for blog; products filtered by category/price/availability; results ranked with `ts_rank` then similarity.
- Slugs: globally unique per entity type; 301 redirect table for changed slugs.
- Metadata: `SeoMetadata` fields on Product, PoojaService, BlogPost, AstrologerProfile, ProductCategory; fallback templates.
- Prerender: public marketing routes (`/`, `/about`, `/kundali-consultation`, `/pooja/:slug`, `/shop/:slug`, `/blog/:slug`, `/ujjain-specials`, `/faq`, `/contact`, `/remedies`, policies) get static HTML at build time from build-time API snapshots; app hydrates. Dynamic/behind-auth routes stay SPA. Nginx serves prerendered HTML to crawlers and first paint; humans get the same HTML. (Implementation detail fixed in Phase 6; see OD-09.)

---

## 12. Security architecture

- HTTPS only, HSTS, secure cookies, `X-Content-Type-Options`, `Referrer-Policy`, CSP (report-only first, then enforcing with per-source allowlist for Razorpay + fonts + Sentry).
- CORS allowlist from env; credentials only for the app origin.
- DRF: object-level permissions on every view; queryset scoping by role; no `Model.objects.all()` in views.
- Validation: serializers + Zod mirrors; file-type sniffing; phone normalisation (`+91`); slug generation; HTML sanitisation for admin-authored rich text (`bleach` allowlist).
- Rate limits: anonymous 60/min, authenticated 300/min, auth endpoints tighter, webhooks exempt but signature-verified.
- Audit: `AuditLog` for admin/astrologer privileged mutations with actor, entity, before/after diff (redacted), IP, UA, request id.
- Secrets: `.env` only, never in repo; `DEBUG=False` in prod; Django `SECRET_KEY` ≥ 50 chars; separate keys per environment.
- PII: birth details encrypted, questions encrypted; logs scrub email/phone/DOB; Sentry `before_send` filter; no message bodies in logs.
- Backups: nightly `pg_dump` to off-host object storage, 30-day retention, restore drill documented.

---

## 13. Deployment topology

```
                 ┌──────────── Nginx (TLS termination) ────────────┐
                 │ /            → React build (static, prerendered) │
                 │ /api,/admin  → app:8000 (ASGI)                   │
                 │ /ws          → app:8000 (upgrade)                │
                 │ /media (dev) → volume                            │
                 └──────────────────────────────────────────────────┘
   app (Daphne, 2–4 workers)   celery-worker (2)   celery-beat   postgres:16   redis:7
```

- Docker Compose for dev/local and a production compose variant; images built in CI, deployed with a release step (`migrate`, `collectstatic`, healthcheck).
- Env matrix: `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `RAZORPAY_KEY_ID/SECRET/WEBHOOK_SECRET`, `AWS_*`, `EMAIL_*`, `WHATSAPP_*`, `SENTRY_DSN`, `FERNET_KEY`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`.
- Zero-downtime expectation: rolling container replace; migrations must be backward-compatible for one release (additive columns, no destructive rename in the same deploy).

---

## 14. Observability & operations

- Structured JSON logs (request id, user id, route, status, duration); `X-Request-ID` returned to clients.
- Sentry for backend exceptions, Celery failures, frontend errors (release-tagged).
- Metrics endpoints: `/healthz` (liveness), `/readyz` (DB + Redis + queue depth).
- Payment reconciliation dashboard + alert on webhook signature failures / stuck CREATED payments > 30 min.
- Runbooks: payment stuck, webhook outage, slot double-booking incident, restore-from-backup, Fernet key rotation.

---

## 15. Testing strategy (architecture-level)

| Layer | Tool | Focus |
|---|---|---|
| Backend unit | pytest + pytest-django | services, pricing, slot logic, commission math |
| Backend API | DRF APIClient + factory_boy | contracts, error envelope, filters, validation |
| Permission suite | pytest parameterized | the 10 mandated cases + matrix coverage |
| Realtime | Channels `WebsocketCommunicator` | auth, membership, message order, unauthorized close |
| Payments | mocked gateway + real signature vectors | verify, webhook idempotency, failure/replay |
| Frontend unit | Vitest + Testing Library | schemas, hooks, permission gates, cart math |
| E2E | Playwright | register → book → pay (mock) → confirm; cart → order; chat across two users |
| Responsive | Playwright viewports | 360/390/768/1024/1440, no overflow |
| Load | k6 (phase 6) | catalogue reads, slot listing |

CI gate: lint (ruff, eslint), typecheck (mypy on services optional, tsc strict), backend tests, frontend tests, `docker compose build`, migration check (`makemigrations --check`).

---

## 16. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Razorpay webhook misconfigured in prod | Paid orders stuck | Reconciliation job + admin "re-verify payment" action |
| Slot race under concurrency | Double booking | Partial unique index + `select_for_update` + tests |
| SPA SEO weakness | Organic traffic loss | Prerender plan (ADR-010), sitemap, JSON-LD, phase-6 crawl audit |
| Shared product management abuse | Bad catalogue edits | Audit log + soft delete + image history; per master prompt no ownership restriction |
| WhatsApp template rejection | Missing notifications | Email fallback; provider abstraction (OD-05) |
| Sensitive birth data exposure | Legal/trust damage | Encryption, field-level serializers, permission tests, log scrubbing |
| Scope creep (coupons, payouts, live video) | Delay | Explicit out-of-scope list, new requests enter roadmap deliberately |
