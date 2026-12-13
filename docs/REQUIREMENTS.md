# REQUIREMENTS — Astro Platform (working name: "Ujjain")

> Status: **Phase 0 — approved for implementation once open decisions in `OPEN_DECISIONS.md` are confirmed.**
> Sources: `Astro Website Requirements.pdf` (25 pages, primary business source) + Master Development Prompt (technology, roles, permissions, modules, acceptance criteria).

---

## 1. Source analysis

### 1.1 PDF page map

| PDF pages | Content | Where captured |
|---|---|---|
| 1 | Hero headline options, primary CTAs, "What We Offer" 3 cards | §4.1, §5 |
| 2 | Why Choose Us (trust points), Why Ujjain copy | §4.1, §5 |
| 3 | How It Works (5 steps), Featured Products | §4.1, §5 |
| 4 | Pooja & Anushthan categories + disclaimer wording | §4.3 |
| 5 | About Us (story, approach, values) | §4.2 |
| 6–8 | Kundali Consultation: hero, 6 categories, 5-step booking, secure Kundali form fields | §4.4 |
| 9 | Book a Consultation layout + confirmation content | §4.4 |
| 10 | Pooja & Anushthan page + per-pooja page contract | §4.3 |
| 11 | Shop categories + product page field contract | §4.5 |
| 12 | Ujjain Specials (own page) | §4.6 |
| 13 | Remedies page (Concern → Understand → Consult → Remedy) | §4.7 |
| 14 | Blog / Knowledge Centre categories + seed topics | §4.8 |
| 15 | FAQ groups (consultation, pooja, products) | §4.9 |
| 16 | Contact form fields, purpose dropdown, channels | §4.10 |
| 17 | Cart + checkout confirmation content | §4.11 |
| 18 | Mandatory website features (payments, WhatsApp, booking, e-commerce, optional dashboard) | §4.12 |
| 19 | Admin panel capabilities | §4.13 |
| 20 | Footer links, 6 legal policies, mandatory disclaimer | §4.14 |
| 21 | "How the 3 businesses connect" ecosystem narrative | §2 |
| 22 | Navigation, CTA triad, positioning | §5.1 |
| 23–25 | **Visual references** (desktop home, product page, satisfaction/footer mock). Archived in `docs/assets/` | §6, `DESIGN_SYSTEM.md` |

### 1.2 What the PDF asks for, restated

One integrated ecosystem — not three sites:

```
DISCOVER (shop Ujjain offerings) → UNDERSTAND (kundali analysis)
→ GUIDANCE (personalised astrology) → PRACTICE (pooja / anushthan)
```

Every page must funnel to only three primary actions: **Consult · Book a Pooja · Shop**.

The master prompt adds what the PDF leaves implicit: a **multi-astrologer marketplace** (astrologer profiles, expertise, availability, shared product management), **real-time private chat**, **commission tracking**, and **three role-specific dashboards**.

---

## 2. Product positioning & trust constraints

| Item | Decision |
|---|---|
| Positioning | Online astrological guidance + authentic spiritual services + Ujjain connection |
| Working brand | Kundali Connect (configurable via `PlatformSetting.site_name`; logo is supplied static asset) |
| Locale | India, INR (₹), Asia/Kolkata display timezone, English (Hindi-ready typography) |
| Trust rule | **No fabricated reviews, ratings, customer counts or "trusted by thousands" claims.** Every social-proof number is admin-entered, sourced from real records, and hidden until non-zero. Mock values in the PDF reference images are illustration only. |
| Pricing model | Astrologer sets `price` (optional `discount_price`); the platform adds a **platform fee on top** (default 10%, rule-based) and shows it as a separate line. Customer pays price + fee. Astrologer payout = price; platform revenue = fee. |
| Health claims | Pooja/jaap/anushthan are described as **traditional spiritual practices**, never cures or guarantees. Disclaimer is site-wide (footer + legal page + checkout acknowledgment). |
| Astrology claims | Guidance/reflection framing; "outcomes cannot be guaranteed". |
| Legal copy | 6 policies are drafted as structured content but **must be reviewed by a legal professional** before launch (flagged in `BUSINESS_RULES.md` BR-097). |

---

## 3. Personas & roles

| Role | Definition | Core needs |
|---|---|---|
| **CUSTOMER** | Seeker buying products, consultations or pooja | Discover, book, pay, chat with assigned astrologer, track orders/bookings |
| **ASTROLOGER** | Practitioner listed on the platform; may also be a product seller | Manage own profile/availability, conduct consultations, manage **any** product in the shared marketplace, view shared orders/bookings |
| **SUPER_ADMIN** | Platform owner/operator | Full governance: catalog, astrologers, bookings, orders, payments, commissions, content, settings, analytics |

Role is stored on `User.role`; one role per user in v1. Astrologers are created by Super Admin or via an approval workflow (decision OD-06). Full matrix lives in `PERMISSIONS.md`.

---

## 4. Functional requirements

Requirement IDs are stable and referenced by `DEVELOPMENT_PROGRESS.md`, tests and API docs.

### 4.1 Public site & content — `FR-SITE`

- **FR-SITE-01** Home page with sections: hero (Ujjain temple imagery, headline, 3 CTAs), What We Offer (3 cards), Why Choose Us, Why Ujjain, How It Works (5 steps), Featured Products, Pooja categories, Testimonials (real only), Final CTA, footer.
- **FR-SITE-02** About Us: who we are, Ujjain connection, astrology background, philosophy, approach, values (Authenticity, Transparency, Tradition, Personalised Guidance, Respect).
- **FR-SITE-03** Remedies page structured as Concern → Understand → Consultation → Traditional Remedy (career, marriage, finance + extensible list).
- **FR-SITE-04** Blog / Knowledge Centre with 4 categories (Astrology, Ujjain & Spirituality, Pooja & Remedies, Spiritual Products), listing, detail, related posts, admin-managed.
- **FR-SITE-05** FAQ page grouped by Consultation / Pooja / Products, admin-managed.
- **FR-SITE-06** Contact page: form (name, WhatsApp number, email, purpose dropdown of 5 values, message), WhatsApp/email/Instagram links, "Ujjain, Madhya Pradesh" location; enquiries persist and are triaged in admin.
- **FR-SITE-07** Floating WhatsApp button on all public pages (number from settings, hidden if unset).
- **FR-SITE-08** Footer: quick links (Home, About, Consultations, Pooja, Shop, Ujjain Specials, Blog, Contact), 6 policies, disclaimer, contact block, social links.
- **FR-SITE-09** Six legal pages: Privacy, Terms, Shipping, Cancellation & Refund, Consultation Policy, Disclaimer — admin-editable rich text with version + effective date.
- **FR-SITE-10** Global navigation exactly as PDF §"Simple Website Menu" + right-side Search, Cart, Book a Consultation. Mobile drawer equivalent.
- **FR-SITE-11** Ujjain Specials page with distinct identity; products flagged/curated for Ujjain.

### 4.2 Accounts & profiles — `FR-AUTH`

- **FR-AUTH-01** Registration (email + password + full name + phone), email verification, login, logout, password reset.
- **FR-AUTH-02** JWT access/refresh with rotation + blacklist; refresh token in httpOnly cookie, access token in memory (see `ARCHITECTURE.md` ADR-006).
- **FR-AUTH-03** Customer profile: name, phone, email, optional birth details, addresses CRUD (default address), notification preferences.
- **FR-AUTH-04** Astrologer profile: display name, slug, photo, bio, experience years, languages, specialisations, consultation modes, verification status, accepting-bookings toggle.
- **FR-AUTH-05** Super Admin can create/verify/suspend astrologer and admin accounts.
- **FR-AUTH-06** Object-level isolation: a customer can never read another customer's records (enforced in querysets + permissions, tested).

### 4.3 Pooja & Anushthan — `FR-POO`

- **FR-POO-01** Pooja categories: Graha Shanti, Navagraha Pooja, Mahamrityunjaya Jaap, Rudrabhishek, Shiv Pooja, Mangal remedies, Rahu/Ketu remedies, Personalised Anushthan.
- **FR-POO-02** Pooja service detail contract: name, what it is, traditional significance, who traditionally considers it, what's included, where performed, approximate duration, price, what the customer receives, update/proof policy, images, availability, status.
- **FR-POO-03** Pooja listing with category filter, price sort, search.
- **FR-POO-04** Booking form: service, preferred date (muhurat guidance), sankalp details (name/gotra/birth details as traditionally required), contact WhatsApp + email, notes.
- **FR-POO-05** Booking requires payment; confirmation shows booking ID, service, date/venue, what happens next, contact.
- **FR-POO-06** Super Admin **and any astrologer** may update status, assign practitioners, confirm dates and publish proof (photos/video) + notes visible to the customer (shared management, OD-01 = C). Ownership is recorded for reporting only.
- **FR-POO-07** Customer receives booking + status notifications (in-app, email, WhatsApp where configured).
- **FR-POO-08** Service copy must carry the "traditional practice, not a guaranteed outcome" disclaimer.

### 4.4 Kundali consultation & booking — `FR-CONS`

- **FR-CONS-01** Consultation categories: General Kundali Reading, Career & Profession, Marriage & Relationships, Education, Finance & Business, Dosha / Planetary Analysis.
- **FR-CONS-02** Astrologer directory + profile (expertise, experience, languages, price per category/mode, rating from real reviews only, availability preview).
- **FR-CONS-03** Consultation modes: video call, phone call, and written report (mode set per service offering).
- **FR-CONS-04** Six-step booking wizard: consultation → astrologer (where applicable) → date/time slot → birth details → questions → review → payment → confirmation.
- **FR-CONS-05** Secure Kundali form fields exactly: Full Name, DOB, Time of Birth, Birthplace, Current Location (optional), Gender (optional, only if operationally needed), Consultation Type, Specific Questions, WhatsApp Number, Email. "Birth time unknown" is supported and flagged to the astrologer.
- **FR-CONS-06** Slot availability enforced server-side; no double booking (DB-level uniqueness + transaction), 15-minute hold during payment.
- **FR-CONS-07** Confirmation page/email shows booking ID, type, astrologer, date/time in IST, mode, preparation instructions, contact info, payment status.
- **FR-CONS-08** Astrologer can confirm, reschedule, complete, mark no-show, or cancel with reason; report-mode bookings accept a PDF deliverable.
- **FR-CONS-09** Private conversation channel opened between customer and assigned astrologer for that booking (see `FR-CHAT`).
- **FR-CONS-10** Birth details and questions are private: never logged, never returned in list endpoints, encrypted at rest (ADR-009).
- **FR-CONS-11** Logged-in customers may review astrologers; one review per customer per astrologer. Astrologers and Super Admins moderate reviews before publication and approved ratings update the astrologer profile.

### 4.5 Sacred products (catalogue) — `FR-CAT`

- **FR-CAT-01** Product categories: Charms & Spiritual Accessories, Rudraksha, Yantra, Pooja Essentials, Ujjain Spiritual Products, Gifts, Other Sacred Items (+ nested sub-categories allowed).
- **FR-CAT-02** Product fields per PDF + master prompt: UUID, name, slug, short/long description, price, discount price, stock, SKU, category, images, material, size/weight, usage/wear instructions, traditional significance, what's included, shipping info, availability, is_active, owner (recordkeeping only), timestamps.
- **FR-CAT-03** Product listing: category, price range, availability, search, sort, pagination, Ujjain-special filter.
- **FR-CAT-04** Product detail: gallery, price/discount, availability, stock-aware add-to-cart, tabs (Description, Benefits/Significance, How to Use, Shipping & Returns), related products, reviews (real, moderated), WhatsApp enquiry shortcut, Buy Now.
- **FR-CAT-05** Logged-in customers may review products without a purchase; one review per customer per product. Astrologers and Super Admins moderate reviews before publication; only approved reviews contribute to ratings. Delivered-order reviews are marked as verified purchases.
- **FR-CAT-06** Astrologers may create/edit/delete **any** product (shared catalogue). Ownership recorded for reports/commissions only.
- **FR-CAT-07** Product images validated (type, size, dimensions), stored on S3-compatible storage in production, local media in dev, thumbnails generated.

### 4.6 Ujjain Specials — `FR-UJ`

- **FR-UJ-01** Dedicated page with strong Ujjain identity; curated set of products and offerings tied to Ujjain temple traditions, local items, pooja samagri, souvenirs.
- **FR-UJ-02** Admin can flag a product as Ujjain-special (independently of category) and order the curation.

### 4.7 Cart, checkout, orders — `FR-ORD`

- **FR-ORD-01** Persistent cart for authenticated users; guest cart via session/device token, merged on login.
- **FR-ORD-02** Cart handles stock changes, unavailable products, quantity limits, price refresh with user-visible change notice.
- **FR-ORD-03** Checkout collects/selects shipping address, contact details, shipping method, order summary; totals (including the separate platform-fee line) computed server-side only.
- **FR-ORD-04** Order placement with stock locking in a transaction (prevents overselling), order number generation, snapshot of item name/price/quantity/owner.
- **FR-ORD-05** Historic orders immutable to later product edits (snapshots).
- **FR-ORD-06** Order confirmation page + email/WhatsApp with order ID, items, amount, shipping address, expected delivery, payment status.
- **FR-ORD-07** Order status lifecycle: PENDING_PAYMENT → CONFIRMED → PROCESSING → PACKED → SHIPPED → DELIVERED; plus CANCELLED, RETURN_REQUESTED, RETURNED, REFUNDED. Status history retained.
- **FR-ORD-08** Admin/astrologer ship with carrier + AWB + tracking URL; customer sees tracking and timeline.
- **FR-ORD-09** Cancellation/refund/return flow per policy windows (BR-067..BR-069, BR-076).
- **FR-ORD-10** Customer order history and detail in dashboard, scoped to self.
- **FR-ORD-11** Guest order tracking by order number + contact verification.

### 4.8 Payments — `FR-PAY`

- **FR-PAY-01** Razorpay integration (UPI, cards, net banking, wallets; EMI optional) for orders, consultations and pooja bookings.
- **FR-PAY-02** Server creates gateway order with amount from DB records only; frontend amount is ignored.
- **FR-PAY-03** Signature verification on capture and on every webhook; webhook idempotency by event/payment ID.
- **FR-PAY-04** Payment status reconciled both by redirect callback and webhook (whichever lands first), never double-crediting.
- **FR-PAY-05** Payment records store gateway IDs, method, amount, status, raw payload hash; never card/UPI credentials.
- **FR-PAY-06** Refunds (full/partial) initiated by Super Admin, tracked with gateway refund ID.
- **FR-PAY-07** Failed payments leave items/slots releasable; abandoned payment cleans up holds.
- **FR-PAY-08** Platform fee + astrologer payable recorded per order item and per completed consultation/pooja booking (fee snapshotted; refunds reverse both components proportionally).

### 4.9 Real-time chat — `FR-CHAT`

- **FR-CHAT-01** One private conversation per (customer, astrologer, booking context); created on booking confirmation or on admin action; listed only for participants.
- **FR-CHAT-02** WebSocket messaging via Django Channels, REST fallback for history/send, read receipts, unread counts, timestamps, online presence (best-effort).
- **FR-CHAT-03** Chat is private: a different astrologer can never read, fetch, subscribe or attach to another astrologer's conversation. Enforced on REST, on WS connect, and on attachment URLs.
- **FR-CHAT-04** Message attachments validated (type, size) and served via short-lived signed URLs.
- **FR-CHAT-05** Super Admin access, if ever enabled, must be an explicit audited "support access" action, disclosed in the privacy policy. Default: Super Admin cannot read message bodies (see `PERMISSIONS.md`).

### 4.10 Notifications — `FR-NOTI`

- **FR-NOTI-01** In-app notification centre (unread badge, mark read, mark all read).
- **FR-NOTI-02** Email notifications for auth, bookings, orders, payments, status changes.
- **FR-NOTI-03** WhatsApp notifications where a provider is configured (booking confirmation, payment, shipping, pooja proof).
- **FR-NOTI-04** Celery-driven delivery with retries; failures logged and never block the triggering transaction.
- **FR-NOTI-05** Chat notifications reach only conversation participants; shared order/booking notifications go to all astrologers per business rule BR-070.

### 4.11 Dashboards & admin — `FR-ADM`

- **FR-ADM-01** Super Admin: overview KPIs, astrologers, customers, product categories, products, orders, consultations, pooja services/bookings, payments, commissions, reviews, blog, FAQs, policies, contact enquiries, reports, platform settings, audit log.
- **FR-ADM-02** Astrologer: overview (own consultations + shared marketplace), profile, availability, consultations, all products + management, all orders, all bookings, payment history (visibility only), messages, notifications, reviews, settings.
- **FR-ADM-03** Customer: profile, orders, consultations, pooja bookings, payments, messages, notifications, addresses, account settings.
- **FR-ADM-04** All dashboards responsive (360px → 1440px), with loading, empty and error states.
- **FR-ADM-05** Sensitive admin operations (price/stock edits, refunds, commission changes, user suspension, settings) write to `AuditLog`.

### 4.12 Search & SEO — `FR-SEO`

- **FR-SEO-01** Server-side search across products, pooja services, blog posts (Postgres full-text/trigram) with a single `/search` endpoint.
- **FR-SEO-02** SEO-friendly slugs for products, pooja, blog, categories, astrologers.
- **FR-SEO-03** Per-entity meta title/description/OG image fields editable in admin.
- **FR-SEO-04** Dynamic `sitemap.xml` and `robots.txt`.
- **FR-SEO-05** JSON-LD: Organization, WebSite/SearchAction, Product+Offer, BreadcrumbList, Article, FAQPage, LocalBusiness.
- **FR-SEO-06** Prerendered HTML for crawlable public routes (see ADR-010), canonical URLs, no duplicate content.

---

## 5. Page inventory

Public (React, unauthenticated):

| # | Page | Route | Notes |
|---|---|---|---|
1 | Home | `/` | 11 sections, FR-SITE-01
2 | About Us | `/about` | story, values
3 | Kundali Consultation | `/kundali-consultation` | categories + process + pricing
4 | Book Consultation | `/book-consultation` | 6-step wizard
5 | Pooja & Anushthan | `/pooja` | categories + listing
6 | Pooja Details | `/pooja/:slug` | full contract, Book Now
7 | Shop | `/shop` | category/filter grid
8 | Product Details | `/shop/:slug` | gallery, tabs, reviews
9 | Ujjain Specials | `/ujjain-specials` | curated
10 | Remedies | `/remedies` | concern-based flows
11 | Blog | `/blog` | categories, search
12 | Blog Post | `/blog/:slug` | article, related, JSON-LD
13 | FAQ | `/faq` | grouped accordions
14 | Contact | `/contact` | form + channels
15 | Login | `/login` | email/password
16 | Register | `/register` | + verify email
17 | Cart | `/cart` | stock-aware
18 | Checkout | `/checkout` | address, payment
19 | Payment Result | `/payment/result` | verifying/failed/success states
20 | Order Confirmation | `/orders/:id/confirmation` | also guest token route
21 | Booking Confirmation | `/bookings/:id/confirmation` | consultation + pooja
22 | Search | `/search` | unified results
23 | Policies | `/policies/:slug` | 6 legal pages
24 | Astrologer directory | `/astrologers` | marketplace listing
25 | Astrologer profile | `/astrologers/:slug` | expertise, book CTA
26 | Track order (guest) | `/track-order` | order no + contact
27 | Forgot / reset password | `/forgot-password`, `/reset-password/:token` | |
28 | 404 / 500 | `*` | branded error pages

Authenticated customer (`/account/*`): overview, orders, order detail, consultations, pooja bookings, payments, messages, notifications, addresses, profile, settings.

Astrologer (`/astrologer/*`): overview, profile, availability, consultations, products, orders, bookings, payments, messages, notifications, reviews, settings.

Super Admin (`/admin/*`): overview, astrologers, customers, categories, products, orders, consultations, pooja services, pooja bookings, payments, commissions, reviews, blog, FAQs, policies, enquiries, reports, settings, audit log.

Navigation (desktop header): Home · About Us · Kundali Consultation · Pooja & Anushthan · Shop · Ujjain Specials · Blog · Contact | Search · Cart · **Book a Consultation**.

---

## 6. Design requirements (summary — full spec in `DESIGN_SYSTEM.md`)

- Palette fixed by master prompt: Burgundy `#721F24`, Dark Maroon `#501519`, Antique Gold `#C49A55`, Warm Ivory `#FFF8ED`, Cream `#F5E8D4`, Dark Brown `#38251F`, Warm Grey `#85756A`, Soft Beige `#E7D5BA`.
- Serif headings, sans body, Devanagari-capable fallback.
- Reference structure: top utility bar ("Authentic Spiritual Services · Based in Ujjain"), cream header with gold filigree divider, temple hero, three-offer cards, burgundy "Why Choose Us" band, product cards with gold-framed imagery, burgundy footer with 4 columns + policy links + WhatsApp bubble.
- Mobile-first; tested at 360/390/768/1024/1440; no horizontal overflow; accessible forms (labels, focus rings, error text); motion subtle and `prefers-reduced-motion` aware.

---

## 7. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | P95 API latency < 400 ms for catalogue reads at 100 concurrent users on a 2 vCPU/4 GB host; list endpoints paginated (max 100). |
| NFR-02 | LCP < 2.5 s on 4G mobile for home and product pages; images WebP/AVIF + responsive `srcset` + lazy loading below the fold. |
| NFR-03 | Security: OWASP Top 10 addressed; RBAC + object-level checks on every endpoint and WS connection; rate limiting; audit logs; secrets only via env. |
| NFR-04 | Payments: signature verification, idempotency keys, reconciliation job; zero card data stored. |
| NFR-05 | Privacy: birth details/questions encrypted at rest; access limited to owner + assigned astrologer (+ explicit audited support access); data-retention policy documented. |
| NFR-06 | Availability target 99.5%/month; daily Postgres backups (30-day retention), media bucket versioning. |
| NFR-07 | Accessibility WCAG 2.1 AA: contrast ≥ 4.5:1 for body text, keyboard-operable nav/dialogs/forms, visible focus. |
| NFR-08 | Observability: structured JSON logs, Sentry (backend + frontend), `/healthz` + `/readyz`, Celery task metrics. |
| NFR-09 | All money in `Decimal(12,2)` INR; all timestamps stored UTC, rendered IST; no float math. |
| NFR-10 | Test gates: backend ≥ 80% coverage on business modules, permission suite green, frontend critical-flow tests green before phase exit. |
| NFR-11 | Docker Compose brings up db, redis, backend, worker, beat, frontend, nginx with no host installs beyond Docker. |
| NFR-12 | Content, prices, policies, trust numbers and contact details are admin-editable, not hardcoded. |

---

## 8. Out of scope for v1 (explicit)

- Live video calling infrastructure — consultation happens over an external link (Meet/Zoom/WhatsApp call) the astrologer provides. (Decision OD-08.)
- Astrologer payouts/automated settlements — commissions are recorded and reported; disbursement is manual and tracked as PAID with a reference.
- Coupons, gift cards, loyalty points, subscriptions, affiliate program.
- Multi-currency, multi-language UI (content can be Hindi; UI chrome English in v1).
- Native mobile apps; PWA install is a stretch goal.
- Automated kundali chart generation (ephemeris engine) — the astrologer prepares the reading; optional future integration.
- Marketplace-style bidding, live pooja streaming, donations.

---

## 9. Assumptions (documented, reversible)

| ID | Assumption |
|---|---|
| AS-01 | One role per user; no user needs both astrologer and customer roles in v1. |
| AS-02 | Platform collects payment for all three modules; astrologer earnings (item price) and platform fee are recorded per line/hour; payouts are manual monthly settlements. |
| AS-03 | Product catalogue is shared and platform-wide (per master prompt), not per-astrologer storefronts. |
| AS-04 | A single warehouse/pickup location in Ujjain ships physical goods; flat + free-threshold shipping in v1 (BR-063). |
| AS-05 | Customers may check out as guests; an account is auto-created/linkable by verified email or phone to view history. |
| AS-06 | Consultation slots are generated from weekly availability in 15/30/60-minute grids, IST, with per-date exceptions. |
| AS-07 | WhatsApp notifications use Meta WhatsApp Cloud API templates once approved; SMS is not in v1. |
| AS-08 | Prices are GST-inclusive in v1 with the tax component shown on invoices; tax configuration is a setting (OD-04). |

---

## 10. Acceptance criteria (from master prompt Part 21)

The project is complete only when all of the following are verified and evidenced in `DEVELOPMENT_PROGRESS.md`:

1. Public site works on desktop and mobile (all 28 public routes + policies).
2. All specified pages implemented (no dead links, no "coming soon").
3. Authentication works (register, verify, login, refresh, reset, logout).
4. Role-based permissions work end to end.
5. Astrologers can manage **any** astrologer's products.
6. Astrologers can view shared order and booking information.
7. Customers can access only their own private records.
8. Chat conversations remain private (REST + WebSocket + attachments).
9. Consultation booking works end to end (including double-booking prevention).
10. Pooja booking works end to end (including proof/updates).
11. E-commerce works end to end (cart → payment → shipping → delivery).
12. Payment verification works (signature + webhook + idempotency).
13. Notifications work (in-app + email + WhatsApp where configured).
14. Admin dashboards work.
15. Database migrations work from an empty database.
16. Docker services start successfully.
17. Automated tests pass (backend critical permission suite included).
18. No critical security issues remain.
19. Documentation complete (README, ARCHITECTURE, DATABASE_SCHEMA, API, PERMISSIONS, DOCKER_SETUP, DEPLOYMENT, TESTING, PROGRESS).
20. No major feature left as a placeholder.
