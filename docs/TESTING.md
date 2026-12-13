# TESTING

Current test surface: Phase 1 (authentication, RBAC base classes, response envelope, audit log, catalogue API, seed command), Phase 2 (astrologer directory and slots, booking holds and double-booking, encrypted Kundali privacy, cancellation/transitions, reschedule window/limit/slot swap, report-PDF upload and signed download, platform fees, Razorpay signature verification, webhook idempotency, notifications, content and contact enquiries), Phase 3 (pooja catalogue and seed, shared staff management, pooja booking and fee snapshot, encrypted sankalp birth details, payment fulfilment and commission, status transitions, assignment, private proof uploads and signed downloads, cancellation window) Phase 4 (cart merge, checkout totals, stock reservation/commit, price-change 409, order lifecycle and shipments, guest tracking, refunds/reconciliation, invoice PDF, image upload validation and verified reviews) and Phase 5 (chat REST/WebSocket privacy, notification preferences and Celery retry delivery, role dashboards, and the consolidated PERMISSIONS.md §9 suite). Backend tests run on in-memory SQLite with a fast password hasher and locmem email; nothing touches Postgres or Redis.

---

## 1. Backend

```bash
cd astro-platform/backend
../.venv/bin/python manage.py test                                  # dev settings (sqlite) works too
../.venv/bin/python manage.py test apps tests                       # app suites + consolidated permission suite
../.venv/bin/python manage.py test apps.catalogue.tests.SeedCommandTests -v 2
```

To run against `config.settings.test` explicitly:

```bash
DJANGO_SETTINGS_MODULE=config.settings.test ../.venv/bin/python manage.py test
```

Expected: **201 tests, all passing** with `manage.py test apps tests` (176 app tests plus 25 for chat/dashboard/notification/permission coverage). On the Windows dev host the repo-local interpreter is `.venv-win\Scripts\python.exe` (the committed `.venv` is Linux-only).

| Test module | Covers |
|---|---|
| `apps/accounts/tests.py` | register → verify → login → refresh → me/patched me → logout; duplicate email; indistinguishable login failures; suspended account 403 `ACCOUNT_SUSPENDED`; password reset (request → confirm → single use → old password rejected); anonymous `/auth/me/` 401 with `request_id` |
| `apps/audit/tests.py` | admin creates an astrologer (audited, unusable password, invite email); customer denied 403 `PERMISSION_DENIED`; suspend/activate audited |
| `apps/catalogue/tests.py` | envelope + `meta` pagination; decimal money strings; `stock_status`; category/search/featured/in-stock filters; ordering; detail images and `related`; inactive and soft-deleted products hidden; category tree and astrologer category management; product review moderation and verified-purchase marker; logged-in customer review without purchase; astrologer review moderation and rating aggregate; duplicate review and other-customer order-item rejection; customer cannot moderate; rejected review stays unpublished; product image upload validation |
| `apps/common/tests.py` | role gates; read-only vs writes; owner scoping; verified-customer gate; Fernet round-trip and tamper rejection; 404 envelope + `X-Request-ID`; `/healthz` and `/readyz` |
| `apps/astrologers/tests.py` | public directory shows verified/active profiles only; detail services and categories; mode/category filters; slot endpoint validation; IST slot labels; whole-day exceptions empty the day |
| `apps/consultations/tests.py` | booking holds the slot and snapshots 10% fee on top; Kundali encrypted at rest and absent from lists; owner/assigned-astrologer-only Kundali access; 409 on double booking; unverified customer 403; customer isolation; shared astrologer visibility; policy acknowledgement and birth-time validation; cancel releases slot; cancel window 422; allowlisted transitions and assignment scoping; meeting link permissions; expired holds released; reschedule swaps slots and records history, enforces 24 h window and max 2; report upload completes booking, validates PDF type/size/mode, download restricted to participants or an expiring token |
| `apps/payments/tests.py` | default/global/astrologer fee resolution; unconfigured gateway returns explicit state; configured intent creates a Razorpay order; HMAC signature verify confirms booking once; invalid signature 400; captured-amount mismatch 422; payer-only verify; astrologer read-only payment list; captured + failed webhooks; webhook idempotency by event id; invalid webhook signature; partial refund leaves the order confirmed and the commission pending, a second refund completes it, moves the order to REFUNDED and reverses the commission; over-refund 400 without a gateway call; manual refund without keys; online refund without keys 503; unpaid payment not refundable; customers cannot list or create refunds; reconciliation totals and the paid-order-not-confirmed issue; customer denied reconciliation |
| `apps/pooja/tests.py` | 8-category seed idempotency and disclaimer copy; public listing filters and full detail contract; any astrologer can edit another astrologer's service (audited); customers cannot write the catalogue; verified-customer booking with 10% fee snapshot and encrypted birth details; unverified customer 403; preferred-date validation; customer isolation and shared staff visibility; payment capture confirms the booking and opens a POOJA commission; customer cancel window 422 with staff override; any staff member can schedule/complete any booking; confirmed-date requirement; invalid transition 422; assignment; private proof upload visible only to the owning customer; signed proof download without login and tampered-token rejection; customers cannot publish updates |
| `apps/orders/tests.py` | guest cart token and login merge; stock limit; quantity update/remove; guest checkout totals (subtotal, 10% fee, free shipping above ₹1,499, ₹79 below); stock reservation without decrement; price-change 409 diff; last-unit overselling block; saved-address ownership; payment capture commits stock and opens an ORDER_ITEM commission; unpaid cancel releases reservation; paid cancel restores stock; order scoping; shipment required before SHIPPED; guest tracking with contact check; unique default address; shared product create/stock with customer denial; paid-order invoice is a PDF with valid xref offsets; unpaid order 422 `PAYMENT_REQUIRED`; other customers 404; order detail exposes `refunds`, `invoice_available`, `can_review` and `review_status` |
| `apps/chat/tests.py` | one thread per confirmed booking with a system note; participant-only list/detail/messages/read; unread counters and counterpart notification; 404 for another astrologer, customer and the Super Admin; empty/long/locked message rules; attachment upload, type limit and participant-only download; WS ticket is participant-only, single-use and expiring; `WebsocketCommunicator` proves invalid/mismatched tickets close with 4401, two participants exchange `message.created`/`message.ack`/`message.read`, and ping/pong works; conversation detail reports the counterpart's online state and last-seen time; the conversation list stays at a constant query count when threads are added (presence is prefetched); notification preferences gate optional channels while transactional mail still sends; WhatsApp records SKIPPED without a provider |
| `apps/dashboards/tests.py` | admin KPIs, captured/refunded totals, low stock, pending reviews, conversation count and audit feed without bodies or phone numbers; role isolation for all three dashboards; astrologer profile requirement; customer scoping against a second customer; admin dashboard stays within 40 queries |
| `apps/notifications/tests.py` | failed email/WhatsApp deliveries are retried by the Celery sweep and marked SENT with the attempt count; the attempt cap stops further retries; a transport error leaves the row FAILED for the next sweep; WhatsApp is skipped cleanly without a provider |
| `tests/` (consolidated permission suite) | mandated PERMISSIONS.md §9 cases: astrologer edits/deletes another astrologer's product with audit; shared order and booking visibility; customer isolation (404 on another customer's order, payment, booking; empty notification list); chat privacy for another astrologer and for the Super Admin; unauthorized WS ticket closes with 4401; customer product writes denied; astrologer payment/refund writes denied; Super Admin product update and manual refund succeed with audit rows; shared pooja service and booking updates |
| `apps/content/tests.py` | `seed_content` idempotency (6 categories, 6 policies, 16 FAQs, 4 blog drafts, settings); grouped FAQs; legal-review flag; unknown policy 404; public settings; contact enquiry saved; honeypot; minimum message length; blog list/detail hide drafts until published; category filter and related posts; admin blog create derives a unique slug, stamps `published_at` and writes an audit row; blog/FAQ/policy editors are Super Admin only; unpublished FAQ disappears from the public list; policy version and legal-review flag are editable and audited |

Notes:
- Throttle rates are raised in `config.settings.test` so auth flows are not flaky; production rates live in `base.py`.
- Login failures return 401 with `AUTH_REQUIRED` and the message `Invalid email or password.`
- The audit log is append-only by convention: no update/delete endpoints exist.

---

## 2. Frontend

```bash
cd astro-platform/frontend
bun install
bun run typecheck      # strict tsc --noEmit
bun run build          # typecheck + production bundle
```

The scripts invoke `node_modules/typescript/lib/tsc.js` and `node_modules/vite/bin/vite.js` through Bun because the host `node` may be older than the toolchain requires.

Manual preview:

```bash
cd astro-platform/backend && ../.venv/bin/python manage.py runserver 127.0.0.1:8000
cd astro-platform/frontend && bun run dev        # http://127.0.0.1:5173
```

`/` (home + featured products), `/shop` (grid, filters, pagination), `/shop/:slug` (detail tabs, related) and `/dev/components` (tokens/primitives gallery) should render against the seeded catalogue. There is no automated frontend test runner yet.

---

## 3. CI gates (current)

1. `manage.py makemigrations --check --dry-run` is clean.
2. Backend test suite passes (201 tests: `manage.py test apps tests`).
3. `bun run typecheck` and `bun run build` pass.
4. `docker compose config` validates.

Still to add: automated frontend tests, Playwright booking flow, remaining permission suite cases, and Postgres-backed integration tests.

## 4. Phase 2 manual checks

Done:

- Responsive QA at 360, 390, 768, 1024 and 1440 on home, astrologer directory, astrologer profile, booking wizard and booking confirmation: no horizontal overflow on any of the 25 page/width combinations. The check was run with headless Chrome (DevTools Protocol) against a temporary, deleted QA astrologer/booking; screenshot review found the WhatsApp float covering the wizard's Continue button on mobile, so the float is now hidden on `/book/*` and `/bookings/*` as the design system requires.
- Lighthouse baseline on the home page (Vite dev server, mobile preset): performance 89, accessibility 95, best practices 96, SEO 91. `meta-description`, `document-title` and `html-has-lang` pass; one colour-contrast audit still fails (gold small text on cream). These are dev-server numbers, not a prerendered production build.

Still outstanding:

- Run a real test-mode Razorpay payment end to end with `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` / `RAZORPAY_WEBHOOK_SECRET` set. The full lifecycle (order → signed checkout verify → captured webhook → duplicate webhook → reschedule → report upload/download) has been exercised over HTTP against a local Razorpay-compatible stub, not Razorpay itself. UPI is enabled by Razorpay Standard Checkout (UPI Intent on mobile, dynamic QR on desktop) and needs no extra integration.
- Lighthouse baselines for the astrologer profile, booking wizard and confirmation pages.

## 5. Phase 3 manual checks

Done:

- Seeded the dev database with `manage.py seed_pooja`: 8 categories and 8 services, idempotent on a second run.
- Public pooja listing at `/pooja` rendered 8 service cards with no horizontal overflow at 1440 and 360 px. The detail page at `/pooja/graha-shanti-pooja` showed the full contract, the disclaimer and the booking link, with no overflow at 360 px.
- The primary navigation with the new "Pooja & Anushthan" item fits at 1024 px without overflow.
- Backend tests cover the paid → scheduled → completed flow, owner-only proof visibility and signed proof downloads.

Still outstanding:

- The booking form and confirmation timeline were not visually checked in the browser: the preview browser stopped responding after a runner restart. Both pages pass typecheck and the production build, and their API flow is covered by tests.
- A real Razorpay test-mode pooja payment waits for the owner keys, the same blocker as Phase 2.

## 6. Phase 4 manual checks

Done:

- Guest cart and checkout over HTTP against the dev API: add 2 units, receive `X-Cart-Token`, checkout, then confirm the cart is empty. Totals were ₹1,998 subtotal + ₹199.80 platform fee + ₹0 shipping = ₹2,197.80.
- The temporary order, payment and stock reservation were removed after the check.

Later Phase 4 checks:

- `manage.py migrate` applied the review and refund migrations on the dev database; the live API now returns `rating_avg`/`rating_count` on the product list and serves the Ujjain Specials filter (2 flagged products).
- The refund, invoice, review, moderation and image-upload paths are covered by automated tests (see the table above); the invoice writer is also checked for valid xref offsets, not only a `%PDF` header.

Still outstanding:

- Cart, checkout and order confirmation pages were not visually checked in the browser (the preview browser stopped responding after a runner restart). Typecheck and the production build pass. The new `/ujjain-specials` page and the review section on `/shop/:slug` have not been viewed either.
- A real Razorpay test-mode order payment waits for the owner keys.

## 7. Phase 5 checks

Done:

- `manage.py migrate` applied the chat and notification-preference migrations on the dev database.
- Chat privacy is covered by 15 tests, including the mandated cases 6, 7 and 13: another astrologer cannot read or fetch a conversation or attachment, an invalid or mismatched WebSocket ticket closes with 4401, and the Super Admin has no chat read path.
- Realtime is tested with `channels.testing.WebsocketCommunicator`: two participants connect with separate tickets and exchange a message and a read receipt; the message is persisted once.
- The admin, astrologer and customer dashboard payloads are tested for role isolation, scoping and a bounded query count.
- `daphne` serves the ASGI app; nginx already proxies `/ws/` with upgrade headers and the Vite dev proxy forwards `/ws`.
- Two real browser sessions chatted over the dev server (one incognito customer session and one incognito astrologer session). Both pages showed `Live` on `/messages`; the customer message `Namaste Pandit ji, is the muhurat for Friday confirmed?` appeared in the astrologer tab without a reload, and the astrologer reply reached the customer tab. The temporary users, booking and thread were deleted afterwards (dev DB back to 1 user and 0 conversations).
- `/dashboard` (admin), `/messages` and `/notifications` were viewed at 1440 px and at 360 px. The KPI grid, thread list and notification cards stack to one column at 360 px; no horizontal overflow (`documentElement.scrollWidth` 343 at 360 px and 1423 at 1440 px).
- Failed notifications are now retried by Celery: `notifications.deliver` sends one row with a capped attempt count, and the `notifications.retry_failed` beat entry runs every 300 s. Four tests cover retry, the attempt cap, transport failure and the WhatsApp skip.
- The consolidated PERMISSIONS.md §9 suite exists under `backend/tests/` (21 cases plus extra isolation checks) and runs with `manage.py test apps tests`.

Still outstanding:

- The notification matrix has not been run in staging with a real email provider and approved WhatsApp templates. The adapter records `SKIPPED` until `WHATSAPP_PHONE_ID` and `WHATSAPP_TOKEN` are set.
- A real Razorpay test-mode payment waits for the owner keys (Phase 4 blocker).

## 8. Phase 6 checks (in progress)

Done:

- `content.0002_blogpost` migration applied to the dev database; `seed_content` created 4 unpublished drafts, one per blog category, and stayed idempotent.
- Public `/api/v1/blog/` returns published posts only and supports `?category=`; `/api/v1/blog/<slug>/` returns content, meta fields and up to 3 related posts from the same category.
- Super Admin editors exist at `/api/v1/admin/blog-posts/`, `/api/v1/admin/faqs/` and `/api/v1/admin/legal-pages/`. Customers receive 403. Creations, updates and deletions write audit rows.
- Publishing a post stamps `published_at`; unpublishing clears it. A missing slug is derived from the title and de-duplicated.
- 8 new content tests; full suite 201 tests, all passing.

Still outstanding:

- Public blog pages in the SPA, an admin content screen, contact-enquiry triage, homepage editor, testimonials with consent, SEO (search endpoint, sitemap/robots, JSON-LD, prerender) and the production hardening workstreams.
- No browser check of the new endpoints yet.
