# DEVELOPMENT ROADMAP

Phase 0 (this document set) is complete when approved. Implementation then proceeds phase by phase; **no phase starts before the previous phase's exit criteria are met** (master prompt Part 19).

Estimates assume one senior full-stack developer familiar with Django/React, working with a part-time designer. They are calendar estimates, not guarantees.

---

## Phase 0 — Requirement analysis & architecture ✅ (delivered)

**Deliverables**
- `REQUIREMENTS.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `PERMISSIONS.md`, `API_DOCUMENTATION.md`
- `WORKFLOWS.md`, `BUSINESS_RULES.md`, `DESIGN_SYSTEM.md`, `OPEN_DECISIONS.md`
- `DEVELOPMENT_ROADMAP.md` (this file), `DEVELOPMENT_PROGRESS.md` (checklist), `README.md`
- PDF visual references archived in `docs/assets/`

**Completion condition:** all critical business decisions documented; blocking questions (OD-01…OD-03) answered — ✅ all three answered 2026-12-05.

---

## Phase 1 — Foundation (≈ 2 weeks)

**Goal:** a running, tested, containerised skeleton with auth, RBAC, design system and one vertical slice.

| Workstream | Tasks |
|---|---|
| Repo & tooling | monorepo layout (`backend/`, `frontend/`, `docs/`, `infra/`), pre-commit, ruff/black, eslint/prettier, tsc strict, editorconfig, `.env.example` |
| Backend base | Django 5 project, settings split (base/dev/prod/test), `common` app: UUID base model, timestamps, response envelope, exception handler, pagination, permissions base, encryption utils |
| Data | PostgreSQL 16 via Compose, all Phase 1 models + migrations, seed command for categories/legal/FAQ drafts |
| Auth | custom User, SimpleJWT + refresh cookie, register/verify/login/refresh/logout/reset, Argon2, rate limits, email backend (console in dev) |
| RBAC | role classes, scoped selectors, audit log middleware, `createsuperadmin` command |
| Realtime/infra | Redis, Celery worker + beat, `/healthz` `/readyz`, Docker images (multi-stage), Nginx dev config, docker-compose (db, redis, backend, worker, beat, frontend, nginx) |
| Frontend base | Vite + React + TS + Tailwind tokens from `DESIGN_SYSTEM.md`, router, QueryClient, Zustand, axios client with refresh interceptor, layouts (public/auth/dashboard), component primitives + `/dev/components` gallery |
| Vertical slice | Product model + category tree + `GET /products` + shop grid + product page (read-only) to prove the full stack |
| Docs | `DOCKER_SETUP.md`, `README.md` quick start, `TESTING.md` skeleton |

**Exit criteria**
- `docker compose up` from a clean checkout serves the shop grid and product page with seeded categories.
- Register → verify (console link) → login → refresh → logout works end to end.
- Role gates return 403 for wrong roles; audit entry written for an admin action.
- `makemigrations --check` clean; backend + frontend lint/typecheck/test pass in CI.
- Responsive shell verified at 360/768/1024/1440.

---

## Phase 2 — Public site & astrology (≈ 3 weeks)

| Workstream | Tasks |
|---|---|
| Public content | Home (all 11 sections), About, Remedies, FAQ, Contact (form + triage), policies, WhatsApp float, footer, SEO meta/JSON-LD baseline |
| Astrologers | profiles, public directory, detail, availability editor, exception dates, slot generation + caching |
| Consultations | categories, astrologer services, booking wizard (6 steps), kundali form (encrypted), hold/slot locking, confirmation page, preparation instructions |
| Payments | Razorpay adapter (order, verify, webhook, refund stub), payment result page, idempotency, reconciliation task skeleton |
| Notifications | in-app + email for booking lifecycle (templates) |
| Dashboards (minimal) | astrologer consultations list + status transitions; admin consultation list + assignment |
| Tests | slot race, double-booking, kundali privacy, booking permissions, payment signature + webhook idempotency |

**Exit criteria**
- A real test-mode Razorpay payment books a consultation end to end; slot cannot be double-booked under concurrency (test).
- Confirmation + email + in-app notification delivered; hold expiry releases the slot.
- Birth details never appear in list responses or logs (test asserts).
- Home/consultation pages pass the responsive checklist; Lighthouse SEO ≥ 90 on prerendered home.

---

## Phase 3 — Pooja & Anushthan (≈ 2 weeks)

| Workstream | Tasks |
|---|---|
| Catalogue | pooja categories/services CRUD — shared by astrologers + admin (OD-01=C), detail contract fields, images |
| Booking | booking form (sankalp, preferred date), payment, confirmation |
| Operations | status transitions, assignment, proof uploads (private media), customer-visible updates timeline |
| Notifications | booking + status + proof (in-app/email/WhatsApp if configured) |
| Tests | shared pooja permission suite, proof visibility, cancellation windows |

**Exit criteria**
- Booking paid → scheduled → completed with photo proof visible only to the owning customer.
- Copy review: no guaranteed-outcome language; disclaimer present on listing, detail, confirmation.

---

## Phase 4 — E-commerce (≈ 3.5 weeks)

| Workstream | Tasks |
|---|---|
| Catalogue | all product fields, images/thumbnails, variants deferred, stock service, soft delete, Ujjain-special flag, featured curation |
| Shop UX | listing filters/sort/search, product detail tabs, reviews (verified only), related products |
| Cart | guest token, merge on login, stock/price change handling |
| Checkout | address book, shipping rules/pincode check, server-side totals, order + item snapshots, stock reservation |
| Orders | confirmation, history, detail, cancellation/return requests, admin status + shipment/tracking |
| Payments | order payments, refunds (full/partial), invoice PDF, reconciliation complete |
| Commissions | rules, ledger rows, settlement draft/approve/paid |
| Tests | overselling prevention, snapshot immutability, checkout total authority, refund math, guest tracking |

**Exit criteria**
- Guest and logged-in purchase complete in test mode; stock decrements exactly once; failure releases stock.
- Editing a product afterwards leaves the historical order unchanged (test).
- Return → refund path produces correct platform-fee and astrologer-payable states.
- Shop and product pages meet performance budget (LCP < 2.5 s on throttled 4G).

---

## Phase 5 — Communication & dashboards (≈ 3 weeks)

| Workstream | Tasks |
|---|---|
| Chat | Conversation/Message, REST history + send, Channels consumer, ws tickets, read receipts, presence, attachments (private, signed), unread counters |
| Privacy | participant enforcement on REST/WS/attachments; mandated tests 6–7; **no admin chat access at all** (OD-03) |
| Notifications | full matrix (orders, bookings, pooja, chat, payments), WhatsApp adapter, preferences, Celery retries |
| Admin dashboard | overview KPIs, astrologers, customers, products/categories, orders, consultations, pooja, payments, platform fees/payables, reviews, blog, FAQs, policies, enquiries, reports, settings, audit log |
| Astrologer dashboard | overview, profile, availability, consultations, products (all), orders, bookings, payments, messages, reviews, settings |
| Customer dashboard | overview, orders, consultations, pooja, payments, messages, notifications, addresses, settings |
| Tests | chat privacy suite, WS auth, notification routing, dashboard scoping, role isolation |

**Exit criteria**
- Two browser sessions chat in real time; a third (non-participant) is refused on REST and WS (automated).
- All three dashboards usable at 360px and 1440px with real data; no N+1 on list screens (query-count tests).
- Notification matrix executed in staging (email real, WhatsApp sandbox/template-approved).

---

## Phase 6 — Content, SEO & production readiness (≈ 2.5 weeks)

| Workstream | Tasks |
|---|---|
| Content | blog admin + public pages, FAQ, legal pages with version/effective date, homepage editor, testimonials with consent |
| SEO | slugs + redirects, sitemap, robots, JSON-LD, prerender of public routes, canonical/OG, Search Console verification |
| Performance | image pipeline, code splitting audit, cache headers, DB index review with `EXPLAIN`, k6 smoke (100 concurrent catalogue reads) |
| Security | OWASP review, CSP, rate-limit audit, dependency audit, permission test suite rerun, secrets audit, backup/restore drill |
| Ops | production compose, `DEPLOYMENT.md`, Sentry, log shipping, healthchecks, runbooks, Fernet rotation procedure |
| Docs | `TESTING.md`, `DEPLOYMENT.md`, `DOCKER_SETUP.md`, `DEVELOPMENT_PROGRESS.md` final update, completion report |

**Exit criteria (maps to master prompt Part 21)**
- All acceptance criteria evidenced in `DEVELOPMENT_PROGRESS.md`.
- Backend coverage ≥ 80% on business modules; all mandated permission tests green.
- Production compose deploys to a staging host; migrations run from empty DB; restore drill passes.
- No placeholder features; legal pages flagged and reviewed; SEO crawl clean.

---

## Dependency graph

```mermaid
flowchart LR
  P1[Phase 1 Foundation] --> P2[Phase 2 Astrology]
  P1 --> P4[Phase 4 E-commerce]
  P2 --> P3[Phase 3 Pooja]
  P2 --> P5[Phase 5 Chat & Dashboards]
  P4 --> P5
  P3 --> P5
  P5 --> P6[Phase 6 Production]
```

Payments infrastructure is built in Phase 2 and reused by Phases 3–4; the chat/dashboard phase depends on both service modules existing.

---

## Milestones & review gates

| Milestone | Gate |
|---|---|
| M1 Foundation | demo: shop grid + auth + RBAC + CI green |
| M2 Consultations | demo: book + pay + confirm (test mode) |
| M3 Pooja | demo: booking + proof timeline |
| M4 Store | demo: guest purchase + shipping + refund |
| M5 Platform | demo: chat privacy + three dashboards |
| M6 Launch-ready | staging deploy + security review + docs + acceptance report |

Each gate: code review, tests green, responsive screenshots at five widths, docs updated, no open P0/P1 bugs.

---

## Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Razorpay onboarding/KYC delay | Med | High | Start KYC in Phase 1; test-mode keys allow full build |
| WhatsApp template approval delay | Med | Med | Email + in-app as primary; WhatsApp adapter behind feature flag |
| Slot concurrency bugs | Med | High | DB constraint + `select_for_update` + dedicated race tests |
| SPA SEO underperformance | High | High | Prerender + sitemap + JSON-LD; crawl audit in Phase 6 |
| Shared product editing causes catalogue errors | Med | Med | Audit log, soft delete, image history, admin review queue |
| Scope creep (coupons, payouts, live video, chart engine) | High | Med | Out-of-scope list; changes enter roadmap explicitly |
| Legal policy not reviewed | Med | High | Launch blocker flagged; legal review task in Phase 6 |
| Sensitive data exposure | Low | Critical | Encryption, field guards, log scrubbing, permission tests |
| Media storage misconfiguration | Med | Med | S3 adapter + signed URLs + upload validation tests |

---

## Definition of Done (every task)

1. Implemented per requirement ID(s) and business rules.
2. Backend validation + frontend validation + error/loading/empty states.
3. Permission checks on backend, with a test.
4. Automated tests written and passing; no skipped tests.
5. Docs updated (`API_DOCUMENTATION.md`, `DATABASE_SCHEMA.md`, `DEVELOPMENT_PROGRESS.md`).
6. Responsive check at 360/390/768/1024/1440 where UI is touched.
7. No secrets, no `TODO` in shipped paths, no mock data replacing backend logic.
8. Reviewed by a second pair of eyes (or self-review checklist for solo work).
