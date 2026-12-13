# Kundali Connect — Multi-Astrologer Marketplace

One integrated platform for **Kundali consultations**, **Pooja & Anushthan services**, and **sacred products e-commerce**, rooted in Ujjain.

> **Current status: Phase 1 foundation, Phase 2 consultations, Phase 3 Pooja & Anushthan, Phase 4 e-commerce and Phase 5 chat & dashboards implemented.** The backend includes verified astrologer profiles, consultation booking with encrypted Kundali details, reschedule and private report PDFs, pooja catalogue/booking/proof flows, and the shop: addresses, guest and customer carts with merge-on-login, server-authoritative checkout totals, stock reservation and commit, order snapshots and status history, shipments with tracking, cancellation/return requests, full and partial refunds with a reconciliation report, PDF invoices, product image uploads with byte-level validation, and moderated product and astrologer reviews. The frontend adds the cart, checkout, order confirmation (invoice, refunds and review forms), product categories, the Ujjain Specials page, private messaging, a notification centre with preferences, and role dashboards for admin, astrologer and customer. Chat runs over Django Channels with single-use WebSocket tickets; the Super Admin has no chat read path. Payments go through Razorpay Standard Checkout, which includes UPI (UPI Intent on mobile web, dynamic QR on desktop), cards, net banking and wallets. **201 backend tests pass**; strict typecheck and the production SPA build pass; responsive QA and a home Lighthouse baseline (SEO 91) are recorded in `docs/TESTING.md`. Remaining: live test-mode Razorpay verification with real owner keys, a staging notification run against a real email and WhatsApp provider, and browser checks of the shop pages.

### Run it locally

```bash
cd astro-platform/backend
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py seed_catalogue
../.venv/bin/python manage.py seed_content   # consultation categories, policies, FAQs, settings
../.venv/bin/python manage.py createsuperadmin --email admin@example.com --password 'set-a-strong-password'
../.venv/bin/python manage.py runserver 127.0.0.1:8000

cd ../frontend
bun install && bun run dev        # http://127.0.0.1:5173
```

If port 8000 is already taken on your machine, run Django on another port and start Vite with `VITE_BACKEND_PROXY=http://127.0.0.1:<port>` (see `frontend/.env.example`).

Docker: `cp .env.example .env` then `docker compose up -d --build` → <http://localhost:8080>. See [`docs/DOCKER_SETUP.md`](docs/DOCKER_SETUP.md) and [`docs/TESTING.md`](docs/TESTING.md).

---

## What is being built

| Module | Scope |
|---|---|
| Astrology | Astrologer profiles, expertise, availability, 6 consultation categories, Kundali booking form, payments, reports/meeting links, status tracking |
| Pooja & Anushthan | 8 pooja categories, service detail contract, booking, payment, proof-of-completion updates |
| E-commerce | 7 product categories, shared catalogue (all astrologers can manage all products), cart, checkout, orders, shipping, returns/refunds, verified reviews |
| Ujjain Specials | Dedicated curated storefront section |
| Communication | Private customer↔astrologer real-time chat (privacy enforced server-side), in-app/email/WhatsApp notifications |
| Dashboards | Super Admin, Astrologer, Customer |
| Content | Home/About/Remedies/FAQ/Contact, blog, 6 legal policies, homepage editor |

Stack: **Django 5 + DRF + PostgreSQL + Redis + Celery + Channels** · **React + TypeScript + Vite + Tailwind + TanStack Query + Zustand + RHF + Zod** · **Docker Compose + Nginx** · **Razorpay** · S3-compatible media.

---

## Documentation index

| Document | Purpose |
|---|---|
| [REQUIREMENTS.md](docs/REQUIREMENTS.md) | PDF analysis, page inventory, FR/NFR IDs, acceptance criteria |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, ADRs, module map, realtime, payments, security, deployment |
| [DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | 40+ tables, constraints, indexes, ERD, privacy of Kundali data |
| [PERMISSIONS.md](docs/PERMISSIONS.md) | Role matrix, object-level rules, chat privacy, mandated tests |
| [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) | `/api/v1` endpoints, envelopes, errors, WebSocket protocol, webhooks |
| [WORKFLOWS.md](docs/WORKFLOWS.md) | Booking, payment, order, pooja, chat and payout flows + state machines |
| [BUSINESS_RULES.md](docs/BUSINESS_RULES.md) | BR-010…BR-130 (pricing, slots, refunds, stock, privacy, content) |
| [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | Colour/type tokens, components, page blueprints, responsive QA |
| [DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md) | Phases 1–6, exit criteria, estimates, risks |
| [DEVELOPMENT_PROGRESS.md](docs/DEVELOPMENT_PROGRESS.md) | Requirement-to-implementation checklist (live tracker) |
| [DOCKER_SETUP.md](docs/DOCKER_SETUP.md) | Compose stack, ports, env vars, operations |
| [TESTING.md](docs/TESTING.md) | Test commands, coverage table, CI gates |
| [OPEN_DECISIONS.md](docs/OPEN_DECISIONS.md) | Blocking/non-blocking decisions with recommendations |
| [docs/assets/](docs/assets/) | PDF visual references (home, product page, testimonials/footer) |

---

## Repository layout (current)

```
astro-platform/
  docs/                       # Phase 0 specs + DOCKER_SETUP + TESTING
  docker-compose.yml          # db, redis, backend, worker, beat, nginx
  backend/
    manage.py, requirements.txt
    config/                   # settings/{base,dev,prod,test}, urls, celery, wsgi/asgi
    apps/common/              # BaseModel/UUID PK, envelope renderer, exception
                              # handler, pagination, RBAC permissions, middleware,
                              # Fernet encryption, health probes
    apps/accounts/            # User + roles, email tokens, SimpleJWT endpoints,
                              # admin astrologer accounts, createsuperadmin
    apps/audit/               # append-only AuditLog + admin listing
    apps/catalogue/           # Category (tree), Product, ProductImage,
                              # read-only API + seed_catalogue
  frontend/
    src/lib/                  # axios client (refresh retry), INR formatting
    src/components/           # layout, product card, ui primitives
    src/pages/                # Home, Shop, Product, Components, 404
    src/store/                # Zustand auth store
  backend/apps/               # + astrologers, consultations, payments,
                              #   notifications, content (Phase 2), pooja (Phase 3),
                              #   orders (Phase 4)
  infra/                      # backend/frontend Dockerfiles + nginx.conf
  .env.example
```

---

## Key decisions already fixed

- Three roles only: `SUPER_ADMIN`, `ASTROLOGER`, `CUSTOMER`.
- Astrologers share the product catalogue **and Pooja services/bookings**: any astrologer can edit/delete any product or pooja service and operate any pooja booking; ownership is recorded for reporting only.
- Astrologers see **all** orders and consultation bookings; only Super Admin mutates payments/refunds.
- Pricing: the astrologer sets the price; a **platform fee (default 10%) is added on top** and shown as a separate line. Astrologer payout = price; platform revenue = fee.
- Chat is strictly private: only the customer and the assigned astrologer. **Super Admin has no access of any kind.**
- Payments verified server-side (Razorpay signature + webhook, idempotent).
- No fabricated reviews, ratings, customer counts or guarantees.
- Palette: burgundy `#721F24`, gold `#C49A55`, ivory `#FFF8ED`; serif headings, sans body.

---

## Next action

**Phase 5 remaining work**: run two browser sessions against the dev server to confirm live chat, view `/dashboard`, `/messages` and `/notifications` at 360 and 1440 px, and run the notification matrix in staging (real email, WhatsApp templates, Celery retries). Also outstanding: a real test-mode Razorpay payment (order, pooja and consultation) with owner keys, and browser checks of the cart, checkout and confirmation pages. UPI needs no separate integration — Razorpay Standard Checkout enables UPI Intent on mobile web and a dynamic QR on desktop. WebP re-encoding of uploaded images needs Pillow and stays deferred. The Phase 1 Docker smoke run is still outstanding (see `docs/DEVELOPMENT_PROGRESS.md`).


Run this command when you make any changes in frontend
docker compose up -d --build --force-recreate nginx