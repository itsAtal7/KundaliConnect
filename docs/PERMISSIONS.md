# PERMISSIONS — Access Control Specification

Three roles, one `User.role` column, enforced **server-side on every request and WebSocket connection**. Frontend permission gating is cosmetic only.

Roles: `SUPER_ADMIN`, `ASTROLOGER`, `CUSTOMER`.

---

## 1. Authorization model

1. **Authentication** — `IsAuthenticated` by default on all `/api/v1/` routes except the explicit public allowlist (§7).
2. **Role gate** — DRF permission classes (`IsSuperAdmin`, `IsAstrologer`, `IsCustomer`, `IsAstrologerOrAdmin`).
3. **Object scope** — querysets are always scoped (`get_queryset` filters by `request.user` for customers; astrologers see shared catalogue/order data but only their own conversations; admins see all).
4. **Object-level check** — `has_object_permission` on retrieve/update/delete for anything personal.
5. **Field-level guard** — serializers omit private fields by role (birth details, internal notes, gateway signatures, customer contact data where not needed).
6. **Audit** — privileged mutations write `AuditLog` (actor, entity, before/after, IP, request id).

**Never** rely on: hidden buttons, route guards, client-side role flags, or UUID unguessability.

---

## 2. Mandated permission matrix (authoritative)

| Feature | Super Admin | Astrologer | Customer |
|---|---|---|---|
| View all products | Yes | Yes | Yes |
| Create products | Yes | Yes | No |
| Edit own products | Yes | Yes | No |
| Manage **any** astrologer's products | Yes | Yes | No |
| Delete **any** astrologer's products | Yes | Yes | No |
| View all purchases | Yes | Yes | No |
| View all orders | Yes | Yes | No |
| View all consultation bookings | Yes | Yes | No |
| View all payment statuses | Yes | Yes | No |
| View all booking history | Yes | Yes | No |
| Access own conversations | Yes | Yes | Yes |
| Access another astrologer's conversations | Authorized Super Admin access only | **No** | **No** |
| Manage astrologer accounts | Yes | No | No |

For customers, "No" under shared visibility means **only their own records** are accessible.

### Explicit non-permissions for astrologers (must be tested)

- Cannot create/edit/delete **users**, astrologer accounts, roles or platform settings.
- Cannot modify **payment records** (no create/update/delete; read-only status visibility).
- Cannot initiate refunds or change order totals.
- Cannot modify **another astrologer's bookings** (status changes limited to bookings assigned to them).
- Cannot read **another astrologer's conversations**, messages or attachments.
- Cannot access **customer birth details** for bookings not assigned to them.
- Cannot approve their own reviews or publish blog/legal content unless granted a content permission (see §8).

> Distinction per master prompt: shared **product** management ≠ shared **money/booking** mutation rights.

---

## 3. Full capability table (by module)

Legend: **F** full (create/read/update/delete as applicable) · **R** read only · **S** scoped to own/assigned · **A** audited support access · — denied.

| Capability | Super Admin | Astrologer | Customer |
|---|---|---|---|
| Platform settings, homepage copy, policies | F | — | — |
| Roles, staff accounts | F | — | — |
| Astrologer accounts create/verify/suspend | F | S (own profile edit) | — |
| Customer records | F | R (name/contact for their bookings & shared orders, minimal fields) | S |
| Own profile & addresses | F | F | F |
| Product categories | F | F | R |
| Products (all) | F | F | R (active only) |
| Product images | F | F | R |
| Stock adjustments | F | F | — |
| Ujjain-special curation | F | F | R |
| Reviews moderation | F | F (shared moderation) | S (create own product/astrologer review) |
| Consultation categories & content | F | R | R |
| Consultation services (pricing) | F | S (own offerings) | R |
| Astrologer availability | F | S (own) | R |
| Consultation bookings — view | All | All (shared) | Own |
| Consultation bookings — status update | All | Assigned only | Cancel own (before window) |
| Consultation birth details / questions | All (audited) | Assigned only | Own |
| Report upload / meeting link | All | Assigned only | — |
| Pooja categories & services | F | F (shared) | R |
| Pooja bookings — view | All | All (shared) | Own |
| Pooja bookings — status/proof updates | All | All (shared) | — |
| Orders — view | All | All (shared) | Own |
| Orders — status/tracking update | F | F (fulfilment ops) | — |
| Orders — refund / amount change | F | — | — |
| Payments — view | All | All (status only, no instrument data) | Own |
| Payments — create/verify/refund | F (system for create/verify) | — | S (pay own payable only) |
| Commissions — view | All | Own | — |
| Commissions — rules/settlements | F | — | — |
| Conversations — read/send | A (only with explicit support-access action, audited) | Assigned conversation only | Own conversations only |
| Notifications | All | Own | Own |
| Blog posts / FAQs | F | — (unless content permission) | R (published) |
| Contact enquiries | F | — | create only |
| Reports / analytics | All | Scoped operational reports (own consultations + shared sales) | — |
| Audit log | R | — | — |

**Pooja (OD-01, answered):** pooja services and bookings are **shared** between Super Admin and astrologers, exactly like products. Any astrologer may create/edit/delete any pooja service and operate any pooja booking (dates, assignment, proof, status). Ownership is recorded for reporting only. Money operations (refunds, fee rules, payment records) remain Super Admin only.

---

## 4. Object-level rules (normative)

### 4.1 Products — shared catalogue

```
allow create: role in (SUPER_ADMIN, ASTROLOGER)
allow update/delete: role in (SUPER_ADMIN, ASTROLOGER)   # regardless of owner_id
allow read: everyone for is_active=True, deleted_at IS NULL
record owner: products.owner_id = actor on create (never changed on edit; admin can reassign)
on delete: soft delete (deleted_at), audit entry with before-snapshot
on price/stock edit: audit entry
```

Tests must prove: Astrologer A edits and deletes Astrologer B's product (mandated cases 1–2).

### 4.2 Orders & bookings — shared visibility, restricted mutation

```
allow read orders: SUPER_ADMIN, ASTROLOGER (all), CUSTOMER (own)
allow update order.status/shipment: SUPER_ADMIN, ASTROLOGER
allow refund / total change: SUPER_ADMIN only
allow read consultation bookings: SUPER_ADMIN, ASTROLOGER (all), CUSTOMER (own)
allow status update booking: SUPER_ADMIN, or ASTROLOGER where booking.astrologer_id == actor.astrologer
allow read kundali_details: owner customer, assigned astrologer, SUPER_ADMIN (audited)
```

### 4.2b Pooja — shared management (OD-01 = C)

```
allow create/update/delete pooja_service: SUPER_ADMIN, ASTROLOGER   # any service, any owner
allow read pooja_bookings: SUPER_ADMIN, ASTROLOGER (all), CUSTOMER (own)
allow status/proof/assign/date updates: SUPER_ADMIN, ASTROLOGER (any booking)
allow refunds / fee changes: SUPER_ADMIN only
record owner: pooja_services.owner_id = actor on create (reporting only, never restricting)
audit all privileged pooja mutations
```

### 4.3 Chat — strict privacy, **no admin access** (OD-03)

```
read conversation list: only where actor is conversation.customer or conversation.astrologer
read messages: same
send message: same + conversation.is_locked == false + actor active
attach file: same
WebSocket connect: valid single-use ticket AND membership AND active user
Super Admin: NO read access of any kind — no list/detail/messages/attachments endpoint,
  no WebSocket capability, no support-access feature. Dashboard shows at most aggregate
  counts of active conversations (metadata only, never bodies or participants' message text).
```

Tests must prove: Astrologer B gets `403/404` on Astrologer A's conversation REST endpoints, cannot open the WebSocket (close code 4401), and cannot fetch attachments (signed URL refused).

### 4.4 Customer isolation

```
orders, bookings, payments, notifications, addresses, reviews, conversations:
  queryset filter customer_id == request.user.id
list endpoints never accept a `customer` query param that overrides scope for CUSTOMER role
object access to a foreign UUID → 404 (not 403) to avoid existence leaks
```

Tests must prove: Customer A cannot read Customer B's order/booking/payment (mandated case 5).

### 4.5 Astrologer self-service boundaries

```
edit own AstrologerProfile (display fields) but not verification_status/commission_rate (admin-only)
manage own availability & services
complete/cancel own assigned bookings only
cannot change payment records (mandated case 9)
```

### 4.6 Admin-only operations

- User suspension/deletion, role changes.
- Platform settings, commission rules/settlements, refunds.
- Legal page publishing (requires `reviewed_by_legal` toggle).
- Astrologer verification, product owner reassignment.
- Manual payment re-verification / reconciliation actions.
- Support access to conversations (audited, reason required).

---

## 5. Permission classes (backend contract)

| Class | Passes when |
|---|---|
| `IsAuthenticated` | valid access token, active user |
| `IsSuperAdmin` | `role == SUPER_ADMIN` |
| `IsAstrologer` | `role == ASTROLOGER` + profile exists + `verification_status != SUSPENDED` |
| `IsCustomer` | `role == CUSTOMER` |
| `IsAstrologerOrAdmin` | either of the above |
| `IsOwnerOrAdmin` | object `.user_id == request.user.id` or admin |
| `IsAssignedAstrologerOrAdmin` | booking/conversation astrologer matches, or admin |
| `IsConversationParticipant` | membership check, used on REST + WS |
| `ReadOnlyOrAstrologerOrAdmin` | safe methods public, writes restricted |

Object classes combine with **scoped selectors**; a permission class alone is insufficient.

---

## 6. Endpoint → permission map (summary)

Full endpoint list in `API_DOCUMENTATION.md`.

| Endpoint group | Anonymous | Customer | Astrologer | Super Admin |
|---|---|---|---|---|
| `GET /products`, `/categories`, `/pooja-services`, `/consultations` (catalogue) | ✔ | ✔ | ✔ | ✔ |
| `POST/PATCH/DELETE /products` | — | — | ✔ (any product) | ✔ |
| `GET /orders`, `/bookings` | — | own | all | all |
| `PATCH /orders/{id}/status`, `/shipments` | — | — | ✔ | ✔ |
| `POST /refunds` | — | — | — | ✔ |
| `POST /bookings/`, `/pooja-bookings/`, `/orders/checkout/` | — | ✔ | — | ✔ (on behalf, audited) |
| `GET /payments` | — | own | all (status only) | all |
| `GET/POST /conversations/{id}/messages` | — | participant | participant | — (no admin access) |
| `WS /ws/chat/{id}` | — | participant | participant | — |
| `GET /admin/*` | — | — | — | ✔ |
| `GET /astrologer/*` | — | — | ✔ (scoped) | ✔ |
| `POST /contact-enquiries` | ✔ (rate-limited) | ✔ | ✔ | ✔ |

---

## 7. Public allowlist (no auth)

`/auth/register`, `/auth/login`, `/auth/refresh` (cookie), `/auth/verify-email`, `/auth/password-reset/*`, `GET /products*`, `GET /categories*`, `GET /pooja-services*`, `GET /consultation-categories`, `GET /astrologers*` (public profiles), `GET /blog*`, `GET /faqs`, `GET /legal-pages/*`, `GET /homepage`, `GET /settings/public`, `GET /search`, `POST /contact-enquiries`, `POST /webhooks/razorpay`, `GET /healthz`, `GET /readyz`, `GET /sitemap.xml`, `GET /robots.txt`.

Anonymous cart uses a signed `X-Cart-Token`; it never grants access to another user's cart (token is HMAC-bound to a random cart id and rotated on login merge).

---

## 8. Optional content permission (future)

If astrologers are later allowed to publish blog posts, introduce a granular `permissions` JSONB column on `User` (e.g. `content.publish`) rather than new roles. Not in v1.

---

## 9. Mandated permission test suite

| # | Case | Expected | Test file |
|---|---|---|---|
| 1 | Astrologer A edits Astrologer B's product | 200, `updated_by=A`, audit entry | `tests/test_permissions_products.py` |
| 2 | Astrologer A deletes Astrologer B's product | 204, soft-deleted, order history intact | same |
| 3 | Astrologer A views all product orders | 200, includes B's sales | `tests/test_permissions_orders.py` |
| 4 | Astrologer A views all consultation bookings | 200, includes B's bookings | `tests/test_permissions_bookings.py` |
| 5 | Customer A views Customer B's order | 404 | `tests/test_permissions_customers.py` |
| 6 | Astrologer B accesses Astrologer A's conversation (list/detail/messages/attachment) | 404/403 on all | `tests/test_chat_privacy.py` |
| 7 | Unauthorized WS connect to another user's conversation | close 4401, no messages received | `tests/test_chat_ws.py` |
| 8 | Customer creates/updates/deletes product | 403 | `tests/test_permissions_products.py` |
| 9 | Astrologer modifies payment record / initiates refund | 403/405 | `tests/test_permissions_payments.py` |
| 10 | Super Admin performs permitted admin operations | 200 + audit log | `tests/test_permissions_admin.py` |
| 11 | Astrologer A edits/deletes Astrologer B's pooja service | 200/204, audited (OD-01) | `tests/test_permissions_pooja.py` |
| 12 | Astrologer A updates status/proof on Astrologer B's pooja booking | 200, audited (OD-01) | same |
| 13 | Super Admin requests any chat message body/attachment | 403/404 — feature does not exist | `tests/test_chat_privacy.py` |

Additional required: suspended astrologer blocked; unverified customer cannot book/pay; astrologer cannot read unassigned `kundali_details`; customer cannot read another customer's notifications/addresses; anonymous cannot list orders.

---

## 10. Audited actions (minimum set)

`user.role_change`, `user.suspend`, `astrologer.verify`, `astrologer.suspend`, `product.create`, `product.update`, `product.delete`, `product.owner_reassign`, `product.stock_adjust`, `order.status_change`, `order.cancel`, `shipment.create`, `payment.refund`, `payment.reverify`, `commission.rule_change`, `commission.settlement`, `booking.status_change`, `booking.reassign`, `pooja_service.create`, `pooja_service.update`, `pooja_service.delete`, `pooja.status_change`, `pooja.assign`, `pooja.proof_publish`, `review.moderate`, `legal_page.publish`, `settings.update`.

There is no `conversation.*` audit action because no administrative chat access exists (OD-03).

Each entry: actor, role, action, entity type/id, before/after (PII-redacted), IP, user agent, request id, timestamp. Audit log is append-only (no update/delete endpoints; DB user has INSERT/SELECT only in production).
