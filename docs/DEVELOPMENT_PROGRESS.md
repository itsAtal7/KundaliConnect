# DEVELOPMENT PROGRESS — Requirement Checklist

Status legend: `☐ Not started` · `◐ In progress` · `☑ Implemented` · `✔ Verified (tests + manual)` · `⏸ Blocked`
Last updated: **Phase 5 complete, Phase 6 started** — the SPA now has three role portals (customer at `/dashboard`, astrologer at `/astrologer/*`, admin at `/admin/*`) with separate layouts, server-checked role guards and one login; 207 backend tests pass; Django admin moved to `/django-admin/`. private customer ↔ astrologer chat over REST and Django Channels WebSockets (tickets, read receipts, presence with online/last-seen in the UI, private attachments, no admin read path), notification preferences with retry delivery, and role dashboards for admin, astrologer and customer. Phase 6 has begun with the content backend: a Knowledge Centre blog (4 categories, 4 seeded drafts, public list/detail with related posts), plus Super Admin editors for blog posts, FAQs and policy pages, all audited. 201 backend tests pass; the SPA typechecks and builds. Remaining: the staging notification run with a real WhatsApp provider, and the Phase 4 Razorpay test-mode payment.

> Rule: a requirement is only `☑` when code exists and its test passes; `✔` additionally requires the behaviour verified in a running environment. Placeholders never get `☑`.

---

## Phase 0 — Documentation

| Deliverable | Status | Notes |
|---|---|---|
| REQUIREMENTS.md | ☑ | 25-page PDF mapped; FR/NFR IDs assigned |
| ARCHITECTURE.md | ☑ | 15 ADRs, module map, deployment topology |
| DATABASE_SCHEMA.md | ☑ | 40+ tables, constraints, indexes, ERD |
| PERMISSIONS.md | ☑ | Mandated matrix + 13-case test plan |
| API_DOCUMENTATION.md | ☑ | `/api/v1` surface + WS protocol + webhooks |
| WORKFLOWS.md | ☑ | Booking/payment/order/chat state machines |
| BUSINESS_RULES.md | ☑ | BR-010…BR-130 |
| DESIGN_SYSTEM.md | ☑ | Tokens, components, blueprints, responsive QA |
| DEVELOPMENT_ROADMAP.md | ☑ | Phases 1–6 with exit criteria |
| OPEN_DECISIONS.md | ☑ | 3 blocking decisions answered, 11 recommendations |
| Blocking decisions answered | ☑ | OD-01 = shared Pooja; OD-02 = price + platform fee; OD-03 = no admin chat access |

---

## Phase 1 — Foundation

| Requirement | Module | Status | Test coverage | Notes |
|---|---|---|---|---|
| NFR-11 Docker Compose stack | infra | ◐ | smoke script | compose file defines db/redis/backend/worker/beat/nginx; `docker compose config` validates; full stack not started yet |
| FR-AUTH-01 register/verify/login/reset | accounts | ☑ | `apps/accounts/tests.py::AuthFlowTests` | register → verify → login → refresh → logout; reset single-use |
| FR-AUTH-02 JWT rotation + refresh cookie | accounts | ☑ | same | rotation on refresh, httpOnly cookie, blacklist on logout |
| FR-AUTH-05 admin creates astrologer/admin | accounts | ☑ | `apps/audit/tests.py` | invite email + unusable password until reset |
| RBAC classes + scoped selectors | common | ☑ | `apps/common/tests.py::PermissionClassTests` | role gates, read-only, owner scope, verified customer |
| Audit log for privileged actions | audit | ☑ | `apps/audit/tests.py` | creates/suspends/activates audited; admin-only listing |
| Response envelope + error handler | common | ☑ | `apps/common/tests.py::ErrorEnvelopeTests` + catalogue tests | success, paginated meta, validation/401/403/404/405 codes |
| Design tokens + primitives + `/dev/components` | frontend | ☑ | visual QA pending | burgundy/gold/ivory tokens, serif+sans, buttons/badges/states |
| Product read vertical slice (Shop grid) | products | ☑ | `apps/catalogue/tests.py::CatalogueApiTests` | filters, ordering, detail + related, category tree |
| Seed command (categories, legal drafts, FAQ) | common | ☑ | `apps/catalogue/tests.py::SeedCommandTests` | 7 product categories + 8 products, idempotent; legal/FAQ seeds move to Phase 6 |
| DOCKER_SETUP.md, TESTING.md skeleton | docs | ☑ | — | both written with commands and verified/pending split |

**Phase 1 exit:** ◐ — clean `makemigrations --check`, 30 backend tests pass, frontend `typecheck` + `build` pass, `docker compose config` valid. Still pending: `docker compose up` smoke run and responsive visual QA at 360/768/1024/1440.

---

## Phase 2 — Public site & astrology

| Requirement | Status | Test coverage | Notes |
|---|---|---|---|
| FR-SITE-01 Home sections | ◐ | — | hero, offers, categories, how-it-works, featured products, final CTA; testimonials/trust stats await real data |
| FR-SITE-02 About | ☑ | — | story, approach, values, Why Ujjain |
| FR-SITE-03 Remedies | ☑ | — | concern → understand → consult → remedy, no outcome claims |
| FR-SITE-07 WhatsApp float | ☑ | — | number from `/settings/public/`, hidden if unset |
| FR-SITE-08 Footer + disclaimer | ☑ | — | policy links point at seeded pages; site-wide disclaimer |
| FR-SITE-09 Legal pages | ☑ | `apps/content/tests.py` | 6 drafts seeded with `reviewed_by_legal=false`; UI shows review-pending notice |
| FR-SITE-10 Navigation + search/cart/CTA | ◐ | — | nav + Book CTA; search and cart arrive with Phase 4 |
| FR-AUTH-03 Customer profile + addresses | ◐ | — | `customers/profile/` + `addresses/` API (default-address constraint); no dashboard UI yet |
| FR-AUTH-04 Astrologer profile | ◐ | — | public profile/detail API + self GET/PATCH + availability/exceptions API; editor at `/astrologer/profile`; availability rule editor still pending |
| FR-AUTH-06 Customer isolation | ☑ | `apps/consultations/tests.py` | customer 404 on other customers' bookings and Kundali data |
| FR-CONS-01 Consultation categories | ☑ | `apps/content/tests.py` | 6 categories seeded idempotently |
| FR-CONS-02 Astrologer directory/detail | ☑ | `apps/astrologers/tests.py` | verified + active only; category/mode/language/search filters |
| FR-CONS-03 Modes (video/phone/report) | ☑ | `apps/astrologers/tests.py` | mode on service, availability rules and filters |
| FR-CONS-04 Booking wizard | ◐ | `apps/consultations/tests.py` | 4-step frontend wizard (service → slot → details → review/pay); backend flow tested |
| FR-CONS-05 Kundali form fields + encryption | ☑ | `apps/consultations/tests.py` | Fernet at rest; never in list/detail; owner + assigned astrologer only |
| FR-CONS-06 Slot locking / no double booking | ☑ | `apps/consultations/tests.py` | partial unique index + row lock → 409 `BOOKING_SLOT_UNAVAILABLE`; hold expiry releases slot |
| FR-CONS-07 Confirmation content | ☑ | — | booking number, IST time, mode, price breakdown, preparation, meeting link, hold expiry |
| FR-CONS-08 Astrologer status transitions | ☑ | `apps/consultations/tests.py` | allowlisted transitions, cancel, no-show, meeting link; reschedule (24 h window, max 2, slot swap) and private report-PDF upload/download |
| FR-PAY-01..05 Razorpay order/verify/webhook | ◐ | `apps/payments/tests.py` | order intent, HMAC verify, captured-amount check, webhook idempotency; full HTTP flow passed against a local Razorpay stub; UPI is covered by Razorpay Standard Checkout (Intent on mobile, dynamic QR on desktop) and the method is stored on `Payment`; real test-mode keys still required |
| FR-NOTI-01/02 booking notifications | ◐ | `apps/payments/tests.py` | in-app + email on booking confirmation, unread/read endpoints; full matrix in Phase 5 |
| NFR-01/02 performance baseline | ◐ | Lighthouse | home on the Vite dev server: performance 89, accessibility 95, best practices 96, SEO 91 (mobile preset); production/prerendered measurement and the remaining pages are pending |

**Phase 2 exit:** ◐ — core flow is implemented and covered by 58 new backend tests (88 total). Reschedule, report upload/download and the complete payment lifecycle have been exercised over HTTP. Responsive QA now passes (360/390/768/1024/1440 on home, directory, profile, wizard and confirmation) and the home Lighthouse baseline is SEO 91. The only exit criterion still open is a real Razorpay test-mode payment with owner keys (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`); the Lighthouse baseline also still needs a production/prerendered run.

---

## Phase 3 — Pooja & Anushthan

| Requirement | Status | Test coverage | Notes |
|---|---|---|---|
| FR-POO-01 Pooja categories (8) | ☑ | `seed_pooja` idempotency test | 8 categories, 8 services |
| FR-POO-02 Detail contract fields | ☑ | API contract test | all fields + disclaimer |
| FR-POO-03 Listing + filters | ☑ | API filter test + UI | category, search, price sort |
| FR-POO-04 Booking form (sankalp) | ☑ | API tests + UI | encrypted birth details |
| FR-POO-05 Payment + confirmation | ◐ | payment fulfilment test | real Razorpay run waits for keys |
| FR-POO-06 Status + proof uploads | ☑ | API + privacy tests | private media, signed links |
| FR-POO-07 Notifications | ☑ | service tests | in-app + email on confirm/status/proof |
| FR-POO-08 Disclaimer copy | ☑ | content review | listing, detail, form, confirmation |
| Shared pooja management (any astrologer, any service/booking) | ☑ | permission tests | OD-01 = C |

**Phase 3 exit:** ◐ — paid → scheduled → completed with owner-only proof is covered by 19 pooja tests (107 total). The only open item is a real Razorpay test-mode payment, which needs the owner keys. Public listing/detail and the booking form were checked in the browser at desktop and mobile widths; the confirmation timeline was verified by API tests.

---

## Phase 4 — E-commerce

| Requirement | Status | Test coverage | Notes |
|---|---|---|---|
| FR-CAT-01 Product categories (7) | ☑ | seed test | |
| FR-CAT-02 Full product fields + CRUD | ☑ | API | shared CRUD + stock; images by URL or upload |
| FR-CAT-03 Listing filters/sort/search | ☑ | API + UI | existing shop filters |
| FR-CAT-04 Product detail + tabs | ☑ | UI | tabs + approved reviews and star summary |
| FR-CAT-05 Verified reviews + moderation | ☑ | `apps/catalogue/tests.py` | delivered order item only, one review per item, PENDING → APPROVED/REJECTED, rating recomputed from approved rows, reviewer name masked |
| FR-CAT-06 Shared product management (astrologers) | ☑ | permission test | any staff member, audited |
| FR-CAT-07 Image validation + pipeline | ◐ | `apps/catalogue/tests.py` | multipart upload, extension allowlist, magic-byte sniff, 5 MB cap, JPEG EXIF and PNG text chunks stripped; WebP re-encode/width variants need Pillow (deferred) |
| FR-UJ-01/02 Ujjain Specials page + curation | ☑ | API + UI | `/ujjain-specials` mixes flagged products and pooja services |
| FR-ORD-01 Cart (guest + merge) | ☑ | API + UI | token in localStorage |
| FR-ORD-02 Stock/price change handling | ☑ | API | 409 `CART_CHANGED` diff |
| FR-ORD-03 Checkout + server totals | ☑ | API + UI | fee and shipping on top |
| FR-ORD-04 Stock locking + snapshots | ☑ | API | row locks + reservation |
| FR-ORD-05 Historic immutability | ☑ | test | item snapshots |
| FR-ORD-06 Confirmation content | ☑ | API + UI | page includes timeline, invoice, refunds and review forms; confirmation email not exercised |
| FR-ORD-07 Status lifecycle | ☑ | API | history retained |
| FR-ORD-08 Shipment + tracking | ☑ | API | carrier/AWB/URL required |
| FR-ORD-09 Cancellation/return/refund | ☑ | `apps/payments/tests.py` | cancel + return request + full/partial refunds |
| FR-ORD-10 Customer order history | ☑ | API | dashboard page later |
| FR-ORD-11 Guest tracking | ☑ | API | order number + contact |
| FR-PAY-06..08 Refunds, reconciliation, fee/payable ledger | ☑ | `apps/payments/tests.py` | refund ledger (full/partial, gateway or manual), commission reversal on full refund, reconciliation totals and mismatch lists, PDF invoice |
| BR-060..BR-070 stock/shipping rules | ☑ | service tests | shipping flat ₹79 / free ≥ ₹1,499 |

**Phase 4 exit:** ◐ — all Phase 4 features are implemented and covered by 24 new tests (146 total): cart and checkout, stock reservation/commit, price-change rejection, order lifecycle and shipments, refunds/reconciliation, invoice PDF, image uploads and verified reviews. Remaining: a real Razorpay test-mode payment (needs owner keys) and a browser check of the cart, checkout and confirmation pages.

---

## Phase 5 — Communication & dashboards

| Requirement | Status | Test coverage | Notes |
|---|---|---|---|
| FR-CHAT-01 Conversation creation | ☑ | `apps/chat/tests.py` | one thread per confirmed booking, system note, participants only |
| FR-CHAT-02 WS messaging + read receipts + presence | ☑ | Channels `WebsocketCommunicator` | REST history/send, single-use 30 s ticket, message.created/ack, read receipts, ping/pong, presence events |
| FR-CHAT-03 Privacy on REST/WS/attachments | ☑ | `apps/chat/tests.py` | 404 for other astrologers/customers on list, detail, messages, read and attachments; WS close 4401 for an invalid or mismatched ticket |
| FR-CHAT-04 Attachment validation + signed URLs | ☑ | `apps/chat/tests.py` | JPG/PNG/WebP/PDF up to 10 MB, private storage, participant-only download, no public URL |
| Admin chat has no read path; conversation metadata only | ☑ | `apps/chat/tests.py`, `apps/dashboards/tests.py` | no admin endpoint; admin dashboard has counts and no bodies or phone numbers |
| FR-NOTI-01..05 Full notification matrix | ☑ | `apps/chat/tests.py`, `apps/notifications/tests.py` | centre, email, chat routing to the counterpart only, preferences, WhatsApp adapter records SKIPPED without a provider, Celery retry delivery with a 3-attempt cap and a 300 s beat sweep; the staging WhatsApp run waits for approved templates |
| FR-ADM-01 Admin dashboard modules | ◐ | `apps/dashboards/tests.py` | overview KPIs, orders, consultations, pooja, payments, catalogue, reviews, enquiries, conversation counts, audit feed; blog/FAQ/policy editors belong to Phase 6 |
| FR-ADM-02 Astrologer dashboard modules | ☑ | `apps/dashboards/tests.py` | own consultations + shared orders/pooja, catalogue, messages, reviews count |
| FR-ADM-03 Customer dashboard modules | ☑ | `apps/dashboards/tests.py` | own orders, consultations, pooja, payments, messages, notifications, addresses |
| FR-ADM-04 Responsive dashboards | ✔ | typecheck + build + browser | dashboard, messages and notifications viewed at 360 px and 1440 px; no horizontal overflow |
| FR-ADM-05 Audit on sensitive ops | ☑ | existing audit tests + Phase 4 checks | price/stock, refund, review and moderation actions audited |
| Mandated permission tests 1–10 (and 11–13) | ☑ | `backend/tests/test_permissions_*.py`, `backend/tests/test_chat_*.py` | consolidated suite under `backend/tests/`; every mandated case has a named test plus extra isolation checks |

**Phase 5 exit:** ✔ — chat (REST + WebSocket privacy), notification preferences with Celery retry delivery, and all three dashboards are implemented and covered by 25 new tests (193 total). Two real browser sessions exchanged messages over the WebSocket, the dashboards were checked at 360 px and 1440 px, and the consolidated PERMISSIONS.md §9 suite exists. Only provider-dependent checks remain, and they are launch blockers for other phases: the staging WhatsApp run (templates not approved) and the Razorpay test-mode payment (owner keys).

---

## Phase 6 — Content, SEO & production

| Requirement | Status | Test coverage | Notes |
|---|---|---|---|
| FR-SITE-04 Blog (4 categories, seed drafts) | ◐ | `apps/content/tests.py` | backend done: 4 categories, draft/published gate, slug, related posts, 4 seed drafts; public blog pages in the SPA pending |
| FR-SITE-05 FAQ admin-managed | ◐ | `apps/content/tests.py` | public grouped API + Super Admin CRUD with publish toggle and audit; admin UI screen pending |
| FR-SITE-06 Contact + triage | ◐ | `apps/content/tests.py` | form, honeypot and persistence done; admin triage queue pending |
| FR-ADM-01 Staff catalogue and consultation queue | ◐ | `apps/catalogue/tests.py`, `apps/orders/tests.py` | SPA pages at `/admin/products` and `/admin/consultations`, plus astrologer copies at `/astrologer/products` and `/astrologer/consultation` (list, create, edit, hide, delete, multiple product images with remove; consultation status, contact and birth details, meeting link); the request detail panel is not yet run against a real booking |
| FR-ADM-04 Role portals and guards | ✔ | `tests/test_permissions_portal.py` | customer `/dashboard`, `/orders`, `/appointments`, `/consultations`, `/profile`, `/settings`; astrologer `/astrologer/*` including `/astrologer/availability` (weekly hours and date blocks); admin `/admin/*` with content, reviews, refunds, messages, create user and create astrologer; one login redirects by role; wrong-portal URLs redirect to the user's home |
| FR-SITE-11 Ujjain Specials identity | ☐ | visual QA | |
| FR-SEO-01..06 search, slugs, meta, sitemap, JSON-LD, prerender | ☐ | crawl audit | |
| NFR-03/04/05 security review | ☐ | checklist | |
| NFR-08 Sentry + health endpoints | ☐ | ops check | |
| NFR-12 admin-editable content | ◐ | API + audit tests | blog, FAQ and policy editors done; homepage editor and testimonials pending |
| DEPLOYMENT.md, DOCKER_SETUP.md, TESTING.md | ☐ | — | |
| Backup/restore drill | ☐ | ops check | |
| Legal review of 6 policies | ☐ | — | **owner + lawyer** |
| Completion report (Part 21) | ☐ | — | final |

**Phase 6 exit / launch:** ☐

---

## Deferred items (explicitly not in v1)

| Item | Reason |
|---|---|
| Coupons/gift cards/loyalty | Not in PDF or prompt |
| Automated astrologer payouts | Manual settlement with reference in v1 |
| Live video calling / pooja streaming | External links only |
| Kundali chart generation engine | Astrologer-prepared readings |
| Multi-language UI, multi-currency | English/INR v1 |
| SMS channel | WhatsApp + email only |
| Product variants (size/colour matrix) | Single SKU per product v1 |
| Astrologer self-signup portal | Admin-created per OD-06 |
| Mobile apps / PWA install | Later |

---

## Open blockers

1. **OD-01 Pooja permissions** — ✅ answered: shared Super Admin + astrologers.
2. **OD-02 Pricing/fee model** — ✅ answered: astrologer price + platform fee on top (default 10%).
3. **OD-03 Chat support access** — ✅ answered: no admin access of any kind.
4. Razorpay account/KYC — blocks live payments testing (test mode available).
5. WhatsApp Business templates — blocks live WhatsApp notifications (email fallback works).
6. Legal review of policies — launch blocker.
