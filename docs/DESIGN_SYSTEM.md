# DESIGN SYSTEM — Astro Platform

Visual direction from the PDF references (archived as `docs/assets/reference-*.png`): warm parchment surfaces, temple architecture, gold filigree, burgundy depth, elegant serif headings, generous whitespace, restrained ornament. Premium and calm — never a busy "tent-site" look.

Reference images:
- `docs/assets/reference-home-desktop.png` — home, offers, why-us band, product strip
- `docs/assets/reference-product-page.png` — product detail with tabs, gallery, trust icons
- `docs/assets/reference-testimonials-footer.png` — satisfaction band, testimonials, final CTA, footer

> Note: mock numbers ("10,000+ happy customers", "4.9/5") are placeholders in the PDF. In the product they render only from real, admin-entered data (BR-089).

---

## 1. Brand foundations

| Token | Value |
|---|---|
| Brand name | `Ujjain` (configurable) |
| Tagline | "Astrology • Spirituality • Remedies" |
| Positioning line | "Authentic Spiritual Services · Based in Ujjain" |
| Voice | Warm, respectful, grounded, never sensational; no fear-based selling; no guaranteed outcomes |
| CTA triad | **Consult** · **Book a Pooja** · **Shop** — repeated consistently |

---

## 2. Colour

### 2.1 Core palette (fixed)

| Purpose | Token | Hex |
|---|---|---|
| Primary | `--c-primary` | `#721F24` |
| Secondary (dark maroon) | `--c-primary-dark` | `#501519` |
| Accent (antique gold) | `--c-accent` | `#C49A55` |
| Background (warm ivory) | `--c-bg` | `#FFF8ED` |
| Surface (cream) | `--c-surface` | `#F5E8D4` |
| Text | `--c-text` | `#38251F` |
| Text muted | `--c-text-muted` | `#85756A` |
| Border | `--c-border` | `#E7D5BA` |

### 2.2 Derived/semantic tokens

| Token | Value | Use |
|---|---|---|
| `--c-primary-600` | `#5E1A1F` | hover/pressed primary |
| `--c-primary-100` | `#F3E1E0` | selected states, subtle chips |
| `--c-accent-soft` | `#E9D6B6` | dividers, decorative hairlines |
| `--c-surface-strong` | `#EFE0C9` | alternating sections |
| `--c-success` | `#2F6B4F` | paid, delivered, confirmed |
| `--c-warning` | `#A9722B` | pending, low stock |
| `--c-danger` | `#8E2B2B` | failed, cancelled, destructive |
| `--c-info` | `#4A5C6A` | neutral info |
| `--c-focus` | `#C49A55` | 2px focus ring offset |
| `--c-overlay` | `rgba(56,37,31,0.55)` | modal scrim |

Rules:
- Gold is an accent only: hairlines, icons, small labels, hover underline — never large fills or body text.
- Burgundy is for primary buttons, the "Why Choose Us" band, footer and key headings.
- Body text is `--c-text` on `--c-bg`/`--c-surface`; muted only for secondary copy ≥ 14px.
- Contrast: primary/ivory = 8.6:1 ✔, text/ivory = 12.4:1 ✔, muted/ivory = 4.6:1 (≥14px only), gold on burgundy = 5.1:1 ✔; gold on ivory is **not** allowed for text.

### 2.3 Status colour map (dashboards)

`PAID/CONFIRMED/DELIVERED/COMPLETED` → success · `PENDING*/PROCESSING/HELD` → warning · `FAILED/CANCELLED/REJECTED/NO_SHOW` → danger · `SHIPPED/IN_TRANSIT` → info · neutral grey for `DRAFT/ARCHIVED`. Always pair colour with a label/icon (never colour-only meaning).

---

## 3. Typography

| Role | Family | Weights | Sizes (desktop → mobile) |
|---|---|---|---|
| Display / H1 | Cormorant Garamond (serif) | 500, 600 | 56/64 → 34/40 |
| H2 | Cormorant Garamond | 500, 600 | 40/48 → 28/34 |
| H3 | Cormorant Garamond | 600 | 28/36 → 22/30 |
| H4 / card title | Cormorant Garamond | 600 | 22/28 → 19/26 |
| Body | Inter (sans) | 400, 500 | 16/26 → 15/24 |
| Body small | Inter | 400 | 14/22 |
| Label / nav | Inter | 500, 600 | 14/20, letter-spacing 0.02em |
| Eyebrow | Inter uppercase | 600 | 12/16, tracking 0.14em |
| Price | Inter | 600 | 20/28 (tabular numerals) |
| Devanagari | Noto Serif Devanagari (headings) / Noto Sans Devanagari (body) | 400–600 | — |

- Self-host fonts (`woff2`, `font-display: swap`, preload heading + body).
- Max line length 65–72ch for prose; headings can be wider.
- No all-caps body text; uppercase only for eyebrows/labels.

---

## 4. Spacing, radius, elevation, layout

```
--space-1: 4px   --space-2: 8px   --space-3: 12px  --space-4: 16px
--space-5: 20px  --space-6: 24px  --space-8: 32px  --space-10: 40px
--space-12: 48px --space-16: 64px --space-20: 80px --space-24: 96px
--radius-sm: 8px  --radius-md: 12px --radius-lg: 16px --radius-xl: 24px --radius-pill: 999px
--shadow-sm: 0 1px 2px rgba(56,37,31,.06), 0 1px 3px rgba(56,37,31,.08)
--shadow-md: 0 6px 18px rgba(56,37,31,.10)
--shadow-lg: 0 18px 40px rgba(56,37,31,.14)
```

- Container: `1280px` max, gutters 16 (mobile) / 24 (tablet) / 32 (desktop).
- Grid: 4 cols < 640, 8 cols 640–1023, 12 cols ≥ 1024. Gutter 16/20/24.
- Section rhythm: 64/80/96 px vertical by breakpoint; alternating background `--c-bg` / `--c-surface`.
- Cards: radius 16, 1px `--c-border`, shadow-sm, hover shadow-md + `translateY(-2px)`.
- Decorative motifs: 1px gold hairlines, sun/temple line-art at ≤ 8% opacity, small lotus divider between major sections. Contain ornaments to edges; never behind body text.

Breakpoints: `sm 640`, `md 768`, `lg 1024`, `xl 1280`, `2xl 1536`. Primary testing widths: **360, 390, 768, 1024, 1440**.

---

## 5. Components (inventory & specs)

### Buttons
| Variant | Spec |
|---|---|
| Primary | burgundy fill, ivory text, pill, 44px min height, hover `--c-primary-600`, active scale 0.98 |
| Secondary | transparent, burgundy border 1px, burgundy text; hover burgundy 6% fill |
| Ghost | text-only + gold underline on hover |
| Gold | gold fill, `--c-text` label — only on dark burgundy surfaces |
| Destructive | danger fill, confirmation required |
| Icon button | 40×40, radius pill, `aria-label` mandatory |
States: default/hover/focus-visible/pressed/disabled/loading (spinner, label retained, width locked). Disabled uses 45% opacity + `cursor-not-allowed`, never colour alone.

### Form controls
- Labels always visible above inputs (no placeholder-as-label). Optional fields marked "(optional)".
- Input: 44px height, 1px border, radius 8, 12px padding, focus ring 2px gold + 2px offset.
- Error: danger border + icon + text below; `aria-invalid` + `aria-describedby`; summary at form top for long forms.
- Help text muted 13px. Character counters for questions/review body.
- Select: custom but native-feeling; keyboard navigable. Date inputs: no custom calendar for DOB (native date for reliability) + manual `DD/MM/YYYY` hint; time input with "I don't know my exact time" checkbox.
- OTP-free v1 (email verification links).

### Product card
```
[4:5 image, cream frame, subtle gold border inset]
Eyebrow (category) · Name (serif, 2-line clamp)
Short description (2-line clamp, muted)
₹1,499  ₹1,999 (struck, muted)   [5★ (12)]
[Add to Cart] (primary, full width on mobile)
```
Out of stock: image desaturated 40%, "Notify me"/"Out of stock" instead of CTA. Never fake "only 2 left" unless real stock < 3.

### Price block
`₹` + Indian grouping; discount price first, MRP struck, optional "Save ₹500 (25%)" chip in `--c-primary-100`. Tabular numerals to prevent jitter.

### Pooja / consultation card
Title, 2-line description, duration + mode/venue chips, price, "View details" + "Book".

### Tabs (product page)
Description · Significance · How to Use · Shipping & Returns — underline indicator in gold, ARIA `tablist`, keyboard arrows, URL-hash sync.

### Status badge
Pill, 12px uppercase label + dot: paid/delivered success, pending warning, failed danger, shipped info.

### Stepper (booking)
Horizontal on ≥768 (numbered, gold connector, current filled burgundy), vertical compact on mobile; shows completed checks.

### Tables (dashboards)
Sticky header, 44px rows, zebra off (use hairlines), right-aligned numeric columns, sortable headers, row actions in a kebab menu, mobile → stacked cards. Pagination footer with page size.

### Modal / Drawer
Scrim `--c-overlay`, radius 24 desktop / sheet from bottom on mobile, focus trap, Escape close, scroll lock, `aria-modal`, restore focus on close.

### Toast
Top-right desktop, bottom-center mobile; 4s auto-dismiss, pause on hover, semantic icon + colour, max 3 stacked.

### Other
Accordion (FAQ, chevron rotation), Breadcrumbs (gold separators), Skeleton (soft shimmer, respects reduced motion), EmptyState (line illustration + one action), ErrorState (retry + support link), Pagination, Rating stars (filled gold, half-star support, count), Image with blur-up placeholder, WhatsApp float (bottom-right, 56px, `--c-success`-tinted brand green, safe-area aware, hides on checkout/payment pages), Cookie/consent banner (opt-in, not pre-checked).

---

## 6. Page blueprints

### 6.1 Home
1. **Utility bar** — "Authentic Spiritual Services · Based in Ujjain" left; Track Order · My Account right (hidden < 768).
2. **Header** — logo + tagline, 8-item nav, search icon, cart with count, "Book a Consultation" primary. Sticky with shadow on scroll; mobile: logo, cart, hamburger → full-screen drawer with the CTA triad.
3. **Hero** — temple image (right or full-bleed with ivory overlay), eyebrow, H1 ("Ancient Wisdom. Authentic Guidance. Sacred Remedies." as an option from PDF), subline, three CTAs; trust row of 3 micro-points below. Mobile: image above text, 3 stacked CTAs.
4. **What We Offer** — 3 cards (Sacred Products, Kundali Consultation, Pooja & Anushthan) with icon, copy, button.
5. **Why Choose Us** — burgundy band, 5–7 points with gold line icons (Ujjain-based, personalised guidance, traditional Vedic practices, authentic products, transparent process, online consultation, pooja coordination).
6. **Why Ujjain** — split image/copy: "Connected to the Sacred Tradition of Ujjain".
7. **How It Works** — 5 numbered steps with gold connectors: Understand → Consult → Receive Guidance → Choose Your Remedy → Stay Connected.
8. **Featured Products** — 4–6 cards from `is_featured`, "View All Products".
9. **Pooja & Anushthan** — category chips + 3–4 cards, "View Pooja Services", disclaimer line.
10. **Testimonials** — only if published real testimonials exist; carousel with dots, no autoplay.
11. **Final CTA** — "Join Our Spiritual Journey" + Consult/Shop/Pooja.
12. **Footer** — 4 columns (brand + socials, Quick Links, Policies, Contact) + disclaimer + copyright; WhatsApp float persists.

### 6.2 Kundali Consultation
Hero (H1 + subheading), category cards (6), "How your consultation works" 5 steps, astrologer preview strip, pricing clarity, FAQ teaser, CTA.

### 6.3 Booking wizard
Stepper + single-column form card (max 720px). Sticky order summary on ≥1024 (price, astrologer, slot, mode). Review step with editable sections. Payment step shows Razorpay-hosted iframe/redirect; hold timer visible ("Slot held for 14:32"). Confirmation: success mark, booking ID, details grid, preparation list, add-to-calendar, contact + chat link.

### 6.4 Product detail
Breadcrumbs · gallery (thumbs left/below, zoom on desktop) · title, rating, price, short description, trust icons (authentic, sourced in Ujjain, quality checked), quantity stepper, Add to Cart + Buy Now, WhatsApp enquiry link · tabs · "You may also like" · reviews with moderation note. Mobile: gallery full-bleed, sticky bottom action bar with price + CTA.

### 6.5 Shop listing
Category chips (horizontal scroll mobile), filter drawer (price, availability, Ujjain special, category), sort select, results count, 2-col grid mobile / 3 tablet / 4 desktop, skeleton grid while loading, empty state with reset filters.

### 6.6 Pooja detail
Hero title + significance, "What's included" checklist, venue/duration/price cards, what you receive, proof/update policy, disclaimer, sticky Book Now.

### 6.7 Dashboards
Left sidebar (collapsible, icon+label, burgundy active pill), top bar with search, notifications bell (unread count), profile menu. Content: page title + primary action, KPI cards (4-up desktop, 2-up tablet, 1-up mobile), then tables/lists as cards on mobile. Empty states guide the first action. Role-aware nav (customer/astrologer/admin) with identical visual language.

### 6.8 Auth
Split layout: form (max 420px) + temple/ornament panel on ≥1024; centered card on mobile. Clear error states, show/hide password, "verify your email" interstitial.

---

## 7. Motion

Library: `motion/react`. Tokens: `--motion-fast: 150ms`, `--motion-base: 220ms`, `--motion-slow: 320ms`, easing `cubic-bezier(.2,.8,.2,1)`.

Allowed: page-section fade/slide-up on first scroll into view (≤ 12px, once), card hover lift, drawer/modal transitions, accordion height, toast slide, skeleton shimmer, add-to-cart micro-confirmation, button press scale.

Avoid: parallax, autoplaying carousels, looping decorative animation, animation on price/stock changes, multiple simultaneous entrance effects.

`@media (prefers-reduced-motion: reduce)` → durations 0.01ms, transforms off, shimmer replaced by static tint.

---

## 8. Imagery & iconography

- Real photography only: Ujjain temples (Mahakal, Ram Ghat), rituals performed respectfully, products on cream linen, no stock-photo "mystic" clichés, no deity imagery used decoratively or commercially without care.
- Aspect ratios: hero 16:9 (mobile 4:5), product 4:5, blog 16:9, pooja 3:2. Always provide alt text (admin field, required for products/blog).
- Formats: AVIF/WebP with JPEG fallback; `srcset` 400/800/1600; lazy below fold; explicit width/height to avoid CLS.
- Icons: 1.5px stroke line icons in gold/burgundy, 24px grid; custom set limited to lotus, kalash, diya, temple, om, rudraksha, yantra, consultation, cart, WhatsApp. Decorative SVG `aria-hidden`.
- No emoji in production UI (PDF uses 🔮🪔🛍️ as shorthand only).

---

## 9. Accessibility

- All interactive elements keyboard-reachable; visible gold focus ring; logical tab order; skip-to-content link.
- Semantic landmarks (`header/nav/main/aside/footer`), one `h1` per page, ordered headings.
- Forms: labels, `aria-invalid`, error text linked, 44px touch targets, autocomplete attributes.
- Images: meaningful alt; decorative `alt=""`.
- Modals/drawers: focus trap, Escape, aria-modal, labelled by title.
- Live regions for toasts and cart updates (`aria-live="polite"`).
- Contrast AA; never colour-only status; captions for video proof.
- Zoom to 200% without loss of function; no horizontal scroll at 320px.
- Language attribute `lang="en"` (switch to `hi` for Hindi content).

---

## 10. Content & copy rules

- Headings short, serif, sentence case. Buttons: verb-first ("Book a Consultation", "Add to Cart", "View All Products").
- Never promise outcomes; use "traditionally practised for…", "may help seekers reflect on…".
- Prices always with `₹`; free shipping threshold stated plainly.
- Error copy: what happened + what to do next; no blame.
- Empty states: explain + one CTA.
- Legal/policy copy is not marketing copy; keep it plain and precise.

---

## 11. Responsive QA checklist (per page)

```
[ ] 360px — no horizontal overflow, nav drawer works, CTAs full-width, sticky bars respect safe-area
[ ] 390px — hero text not clipped, product grid 2-col readable, forms usable with keyboard open
[ ] 768px — 8-col layout, filter sidebar/drawer, tables switch to cards if needed
[ ] 1024px — sticky order summary, 3-col product grid, dashboard sidebar visible
[ ] 1440px — container max-width, no stretched line lengths, decorative motifs clipped correctly
[ ] Touch: 44px targets, no hover-only affordances
[ ] Images: no CLS, correct crops, alt text present
[ ] Forms: all labels/errors visible, keyboard-only completion
[ ] Motion: reduced-motion build verified
[ ] Loading/empty/error states verified per page
```

---

## 12. Implementation notes

- Tailwind config extends theme with the tokens above; no arbitrary hex in components.
- Design primitives live in `src/components/*` with variants via `class-variance-authority` (or equivalent); no page-level one-off buttons.
- Icons via `lucide-react` + custom SVG sprite for spiritual motifs.
- Storybook optional; at minimum a `/dev/components` route renders the primitive gallery in Phase 1 for visual QA.
- Screenshot review at the five widths is part of every UI phase exit.
