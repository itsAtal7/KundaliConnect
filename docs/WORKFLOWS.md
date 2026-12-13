# WORKFLOWS — Booking, Payment, Order, Communication

All amounts, stock and slot decisions are made server-side inside `transaction.atomic()`. Notifications are emitted only after `transaction.on_commit`.

---

## 1. Registration → first purchase (happy path)

```mermaid
sequenceDiagram
  actor U as Customer
  participant F as React SPA
  participant A as API
  participant Q as Celery/Redis
  participant M as Email/WhatsApp

  U->>F: Register (name, email, phone, password)
  F->>A: POST /auth/register
  A->>A: create CUSTOMER (is_email_verified=false)
  A->>Q: send verify email
  Q->>M: email with signed link
  U->>F: click link
  F->>A: POST /auth/verify-email {token}
  A-->>F: verified; auto-login (access + refresh cookie)
  U->>F: browse / add to cart / book
```

Guest carts merge on login; guest checkout is allowed and links/creates the account by verified contact.

---

## 2. Consultation booking & payment

### 2.1 Sequence

```mermaid
sequenceDiagram
  actor U as Customer
  participant F as SPA
  participant A as API
  participant DB as Postgres
  participant RZ as Razorpay
  participant N as Notifications

  U->>F: choose category → astrologer → slot → birth details → questions
  F->>A: GET /astrologers/{slug}/slots?date&service&mode
  A->>DB: generate/cache slots (availability − exceptions − booked)
  A-->>F: available slots (IST)
  U->>F: Review & pay
  F->>A: POST /bookings (Idempotency-Key)
  A->>DB: BEGIN; lock slot; assert AVAILABLE
  A->>DB: INSERT booking(PENDING_PAYMENT) + kundali(encrypted) + slot(HELD, held_until=+15m)
  A->>DB: COMMIT
  A-->>F: booking + hold_expires_at
  F->>A: POST /payments (intent for booking)
  A->>RZ: create order (amount from booking.price_snapshot)
  A-->>F: {payment_id, razorpay_order_id, key_id}
  F->>RZ: Checkout (UPI/card/netbanking)
  RZ-->>F: payment_id + signature
  F->>A: POST /payments/{id}/verify
  A->>RZ: verify signature + fetch payment status
  A->>DB: BEGIN; mark PAID; booking=CONFIRMED; slot=BOOKED; fee/payable rows(PENDING); totals snapshot
  A->>DB: COMMIT
  A->>N: booking confirmed (in-app, email, WhatsApp)
  A-->>F: confirmed booking payload
  F->>U: Confirmation page (booking ID, prep, contact)
```

### 2.2 Booking state machine

```mermaid
stateDiagram-v2
  [*] --> PENDING_PAYMENT
  PENDING_PAYMENT --> CONFIRMED: payment captured
  PENDING_PAYMENT --> CANCELLED: hold expired / payment failed & user abandoned
  CONFIRMED --> IN_PROGRESS: session started (astrologer)
  CONFIRMED --> RESCHEDULED: new slot agreed
  RESCHEDULED --> CONFIRMED: new slot confirmed
  CONFIRMED --> CANCELLED: cancel within window (refund)
  IN_PROGRESS --> COMPLETED: session/report delivered
  CONFIRMED --> NO_SHOW: customer absent
  COMPLETED --> REFUNDED: goodwill refund (admin)
  CANCELLED --> REFUNDED: refund processed
```

Allowed transitions are enforced in `consultations/services.py::transition_booking()` with an explicit allowlist and audit entry.

### 2.3 Race & failure handling

| Situation | Behaviour |
|---|---|
| Two customers pick the same slot | First transaction sets slot `HELD`; second gets 409 `BOOKING_SLOT_UNAVAILABLE` at the DB partial unique index |
| Payment succeeds but redirect lost | Webhook fulfils; reconciliation job catches missing confirmations |
| Webhook arrives before verify call | Fulfilment is idempotent; verify call sees `PAID` and returns 200 |
| Hold expires while paying | Slot released; captured payment is auto-refunded or flagged for admin (BR-031) |
| Astrologer cancels after payment | Booking `CANCELLED` + full refund + priority rebooking notification |
| Report mode | Astrologer uploads PDF (private); customer notified with signed download link; booking → `COMPLETED` on upload |

---

## 3. Pooja booking

```mermaid
sequenceDiagram
  actor U as Customer
  participant F as SPA
  participant A as API
  participant RZ as Razorpay
  participant AD as Admin / Astrologer

  U->>F: choose pooja → preferred date → sankalp + contact
  F->>A: POST /pooja-bookings
  A-->>F: PENDING_PAYMENT + astrologer price + platform fee + payment intent
  F->>RZ: Checkout
  RZ-->>F: signature
  F->>A: POST /payments/{id}/verify
  A->>A: booking CONFIRMED + notify admin & customer
  AD->>A: confirm date, assign practitioner (status SCHEDULED)
  AD->>A: upload proof + note (status COMPLETED)
  A->>U: in-app + email + WhatsApp with proof link
```

States: `PENDING_PAYMENT → CONFIRMED → SCHEDULED → IN_PROGRESS → COMPLETED`, with `CANCELLED`/`REFUNDED` branches. Proof upload is private media; the customer sees a gallery + timeline in their dashboard. **Pooja services and bookings are managed by Super Admin and astrologers alike (OD-01 = C)** — any astrologer may confirm dates, assign practitioners, and publish proof; refunds and fee rules stay admin-only.

---

## 4. E-commerce order

### 4.1 Sequence

```mermaid
sequenceDiagram
  actor U as Customer
  participant F as SPA
  participant A as API
  participant DB as Postgres
  participant RZ as Razorpay
  participant WH as Warehouse

  U->>F: Add to cart (guest or logged in)
  F->>A: POST /cart/items
  A-->>F: cart (live price, stock warnings)
  U->>F: Checkout (address, shipping)
  F->>A: POST /orders/checkout (Idempotency-Key)
  A->>DB: BEGIN; SELECT products FOR UPDATE; validate stock & price
  A->>DB: reserve stock; INSERT order(PENDING_PAYMENT) + items(astrologer price + fee snapshots) + fee/payable rows(PENDING)
  A->>DB: COMMIT
  A-->>F: order + payment intent (grand_total from DB)
  F->>RZ: Checkout
  RZ-->>F: signature
  F->>A: POST /payments/{id}/verify
  A->>DB: pay → PAID; order → CONFIRMED; reserved → committed stock; fee/payable rows become PAYABLE after return window
  A->>WH: new order notification (in-app/email to admins + astrologers)
  A-->>F: confirmation payload
  WH->>A: PATCH status PROCESSING → PACKED
  WH->>A: POST shipment (carrier, AWB)
  A->>U: SHIPPED notification with tracking
  WH->>A: delivered (manual or sync)
  A->>U: DELIVERED + review request
```

### 4.2 Order state machine

```mermaid
stateDiagram-v2
  [*] --> PENDING_PAYMENT
  PENDING_PAYMENT --> CONFIRMED: payment captured
  PENDING_PAYMENT --> CANCELLED: abandoned / failed (stock released)
  CONFIRMED --> PROCESSING
  PROCESSING --> PACKED
  PACKED --> SHIPPED
  SHIPPED --> DELIVERED
  CONFIRMED --> CANCELLED: cancel before packing (full refund)
  SHIPPED --> RETURN_REQUESTED: within return window
  DELIVERED --> RETURN_REQUESTED
  RETURN_REQUESTED --> RETURNED: item received
  RETURNED --> REFUNDED
  CANCELLED --> REFUNDED
```

### 4.3 Stock model

```
available = stock_quantity - reserved_quantity
checkout: reserve (reserved += qty) inside a row-locked transaction
payment success: reserved -= qty; stock_quantity -= qty   (commit)
payment failure/expiry: reserved -= qty                    (release)
cancel before shipment: stock_quantity += qty
return received: stock_quantity += qty (admin decision: restock or damaged)
```

`available < 0` is impossible by constraint; concurrent checkout of the last unit yields 422 `INSUFFICIENT_STOCK` for the loser.

---

## 5. Payment states & reconciliation

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> PENDING: checkout opened / awaiting capture
  CREATED --> FAILED: gateway order creation error
  PENDING --> PAID: signature verified + gateway confirms
  PENDING --> FAILED: payment.failed event / timeout
  PAID --> PARTIALLY_REFUNDED: partial refund
  PAID --> REFUNDED: full refund
  FAILED --> [*]
```

Reconciliation job (`reconcile_payments`, every 15 min):

1. Payments `PENDING`/`CREATED` older than 20 min → query gateway.
2. Gateway says paid → run fulfilment (idempotent).
3. Gateway says failed/expired → `FAILED`, release stock/slot.
4. Gateway unreachable → retry with backoff, alert after 3 failures.
5. Any payment `PAID` whose payable is still `PENDING_PAYMENT` → repair + alert.

---

## 6. Cancellation & refund decision flow

```
Request cancel/return
  ├─ Order, status CONFIRMED/PROCESSING, within 24h of order → auto-approve, refund
  ├─ Order, status PACKED/SHIPPED → return flow (window from delivery date)
  ├─ Consultation, starts_at - now ≥ 24h → full refund, slot released
  ├─ Consultation, < 24h → admin review (no-show policy)
  ├─ Pooja, not yet SCHEDULED → full refund
  └─ Pooja, already performed → no refund (proof exists), goodwill via admin
Refund execution: refunds service → gateway call → Payment status → notifications → audit
```

Exact windows live in `BUSINESS_RULES.md` (BR-038, BR-047, BR-067, BR-068) and are configurable in platform settings.

---

## 7. Chat lifecycle

```mermaid
sequenceDiagram
  participant C as Customer
  participant F as SPA
  participant A as API
  participant W as Channels/Redis
  participant G as Astrologer

  Note over A: conversation auto-created on booking CONFIRMED
  C->>A: POST /chat/ws-ticket {conversation_id}
  A-->>C: {ticket (30s, single-use)}
  C->>W: WS connect /ws/chat/{id}/?ticket=…
  W->>A: validate ticket + membership + active user
  W-->>C: {"type":"ready"}
  C->>W: message.send
  W->>A: chat.services.send_message (persist, unread++, notification event)
  A->>W: group_send message.created
  W-->>G: message.created (if online)
  A-->>G: in-app/email/WhatsApp notification (if offline)
  G->>W: message.read
  W->>A: persist read receipt
  W-->>C: message.read
```

Privacy gates: ticket bound to user+conversation; membership re-checked on connect; every REST endpoint filters by participant; attachments require participant check before signed URL. **Super Admin has no access path at all (OD-03)** — no endpoints, no WS capability, no support-access feature; admin dashboards expose conversation counts only.

---

## 8. Notification matrix

| Event | In-app | Email | WhatsApp | Recipients |
|---|---|---|---|---|
| Register | ✔ welcome | ✔ verify link | — | customer |
| Order placed/paid | ✔ | ✔ receipt | ✔ confirmation | customer; admins+astrologers (new order) |
| Order status change | ✔ | ✔ | ✔ (shipped/delivered) | customer |
| Consultation booked | ✔ | ✔ | ✔ | customer, assigned astrologer, admin |
| Consultation reminder | ✔ | ✔ | ✔ (24 h / 1 h) | customer, astrologer |
| Report uploaded | ✔ | ✔ link | ✔ | customer |
| Pooja booked | ✔ | ✔ | ✔ | customer, admin |
| Pooja status/proof | ✔ | ✔ (proof link) | ✔ | customer |
| New chat message | ✔ | ✔ (offline > 5 min) | optional | counterpart only |
| Payment failed | ✔ | ✔ retry link | — | customer |
| Refund processed | ✔ | ✔ | ✔ | customer |
| Low stock | ✔ | ✔ | — | admins, product owner |
| New enquiry | ✔ | ✔ | — | admins |

Delivery is queued; failures retried 3× then marked `FAILED` and surfaced in admin. Transactional notifications ignore marketing preferences; marketing requires opt-in.

---

## 9. Platform fee & astrologer payout lifecycle (OD-02)

**Pricing:** customer pays `astrologer price + platform fee`; the fee is a separate line at checkout, booking and invoice. Fee rule resolution: astrologer override → category rule → global default (10%). Everything is snapshotted.

1. Payment captured → ledger row (`PENDING`) per order item / booking with `astrologer_price`, `platform_fee`, `total_charged` and the fee-rule snapshot.
2. Order delivered + return window closes (or booking `COMPLETED`) → `PAYABLE`.
3. Admin generates a settlement for a period → `DRAFT` → `APPROVED` → paid via UPI/bank → `PAID` with reference. Astrologer receives `astrologer_price` totals; platform keeps `platform_fee` totals.
4. Refund/return reverses both components proportionally (`REVERSED` / `VOID`), including a negative adjustment when already settled.

Product ownership is recorded on `OrderItem.owner_user_id_snapshot` for payout/reporting only; product editing rights remain shared across all astrologers.
