"""Cart, checkout and order lifecycle (BR-052..BR-068).

Totals are always computed from database rows. Stock is reserved at checkout and
committed on payment capture, so a failed payment releases it.
"""
import uuid
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, BusinessRuleViolation, Conflict, NotFound
from apps.common.sequences import next_number
from apps.payments.services import resolve_platform_fee

from apps.accounts.models import Address

from .models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderStatusHistory,
    Shipment,
)

MONEY = Decimal("0.01")
MAX_LINE_QUANTITY = 99


def quantize(value) -> Decimal:
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def get_cart(user=None, session_key: str | None = None, create: bool = False) -> Cart | None:
    if user is not None and user.is_authenticated:
        cart = Cart.objects.filter(user=user).first()
        if cart is None and create:
            cart = Cart.objects.create(user=user)
        return cart
    if session_key:
        cart = Cart.objects.filter(session_key=session_key).first()
        if cart is None and create:
            cart = Cart.objects.create(session_key=session_key)
        return cart
    return None


def _owner_profile(product):
    from apps.astrologers.models import AstrologerProfile

    if product.owner_id is None:
        return None
    return AstrologerProfile.objects.filter(user_id=product.owner_id).first()


def _line_fee(product, unit_price: Decimal, quantity: int) -> Decimal:
    fee_unit, _ = resolve_platform_fee(
        unit_price, astrologer=_owner_profile(product), category=None
    )
    return quantize(fee_unit * quantity)


def _primary_image(product) -> str:
    images = list(product.images.all())
    if not images:
        return ""
    image = next((img for img in images if img.is_primary), images[0])
    return image.image_url


def cart_payload(cart: Cart | None) -> dict:
    if cart is None:
        return {
            "items": [],
            "item_count": 0,
            "subtotal": "0.00",
            "platform_fee_total": "0.00",
            "shipping_total": "0.00",
            "grand_total": "0.00",
            "currency": "INR",
        }

    items = []
    subtotal = Decimal("0.00")
    fee_total = Decimal("0.00")
    for item in cart.items.select_related("product").prefetch_related("product__images"):
        product = item.product
        unit_price = quantize(product.effective_price)
        line_total = quantize(unit_price * item.quantity)
        fee = _line_fee(product, unit_price, item.quantity)
        available = product.available_stock if product.track_inventory else MAX_LINE_QUANTITY
        items.append(
            {
                "id": str(item.id),
                "product_id": str(product.id),
                "name": product.name,
                "slug": product.slug,
                "image_url": _primary_image(product),
                "quantity": item.quantity,
                "unit_price": str(unit_price),
                "added_price": str(item.added_price_snapshot),
                "line_total": str(line_total),
                "platform_fee": str(fee),
                "available_stock": available,
                "price_changed": unit_price != item.added_price_snapshot,
                "stock_warning": available < item.quantity,
                "is_available": product.is_active and product.deleted_at is None,
            }
        )
        subtotal += line_total
        fee_total += fee

    shipping = Decimal("0.00")
    if subtotal > 0:
        threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
        shipping = (
            Decimal("0.00")
            if subtotal >= threshold
            else Decimal(str(settings.SHIPPING_FLAT_RATE))
        )

    return {
        "items": items,
        "item_count": sum(item.quantity for item in cart.items.all()),
        "subtotal": str(quantize(subtotal)),
        "platform_fee_total": str(quantize(fee_total)),
        "shipping_total": str(quantize(shipping)),
        "grand_total": str(quantize(subtotal + fee_total + shipping)),
        "currency": cart.currency,
    }


def add_item(cart: Cart, product_id, quantity: int) -> CartItem:
    from apps.catalogue.models import Product

    if not 1 <= quantity <= MAX_LINE_QUANTITY:
        raise APIError(
            "Quantity must be between 1 and 99.",
            code="VALIDATION_ERROR",
            errors={"quantity": ["Choose 1 to 99."]},
        )
    product = Product.objects.filter(
        pk=product_id, is_active=True, deleted_at__isnull=True
    ).first()
    if product is None:
        raise NotFound("Product not found.")

    item = CartItem.objects.filter(cart=cart, product=product).first()
    new_quantity = quantity + (item.quantity if item else 0)
    if new_quantity > MAX_LINE_QUANTITY:
        raise BusinessRuleViolation(
            "You can add at most 99 of one product.", code="QUANTITY_LIMIT"
        )
    available = product.available_stock if product.track_inventory else MAX_LINE_QUANTITY
    if available < new_quantity:
        raise Conflict(
            f"Only {available} left in stock.", code="INSUFFICIENT_STOCK"
        )

    if item is None:
        item = CartItem.objects.create(
            cart=cart,
            product=product,
            quantity=quantity,
            added_price_snapshot=quantize(product.effective_price),
        )
    else:
        item.quantity = new_quantity
        item.save(update_fields=["quantity", "updated_at"])
    return item


def update_item(cart: Cart, item_id, quantity: int) -> None:
    item = CartItem.objects.filter(cart=cart, pk=item_id).select_related("product").first()
    if item is None:
        raise NotFound("Cart item not found.")
    if quantity == 0:
        item.delete()
        return
    if not 1 <= quantity <= MAX_LINE_QUANTITY:
        raise APIError(
            "Quantity must be between 1 and 99.",
            code="VALIDATION_ERROR",
            errors={"quantity": ["Choose 1 to 99."]},
        )
    available = (
        item.product.available_stock
        if item.product.track_inventory
        else MAX_LINE_QUANTITY
    )
    if available < quantity:
        raise Conflict(f"Only {available} left in stock.", code="INSUFFICIENT_STOCK")
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])


def merge_cart(user, session_key: str) -> Cart:
    guest = Cart.objects.filter(session_key=session_key).first()
    target = get_cart(user=user, create=True)
    if guest is None or guest.pk == target.pk:
        return target
    for item in guest.items.select_related("product"):
        product = item.product
        if not product.is_active or product.deleted_at is not None:
            continue
        existing = CartItem.objects.filter(cart=target, product=product).first()
        if existing:
            existing.quantity = min(existing.quantity + item.quantity, MAX_LINE_QUANTITY)
            existing.save(update_fields=["quantity", "updated_at"])
        else:
            CartItem.objects.create(
                cart=target,
                product=product,
                quantity=item.quantity,
                added_price_snapshot=item.added_price_snapshot,
            )
    guest.delete()
    return target


def _address_snapshot(user, address_id, shipping_address) -> dict:
    if address_id:
        if user is None:
            raise APIError("Sign in to use a saved address.", code="AUTH_REQUIRED")
        address = Address.objects.filter(pk=address_id, user=user).first()
        if address is None:
            raise NotFound("Address not found.")
        return {
            "label": address.label,
            "recipient_name": address.recipient_name,
            "phone": address.phone,
            "line1": address.line1,
            "line2": address.line2,
            "landmark": address.landmark,
            "city": address.city,
            "state": address.state,
            "pincode": address.pincode,
            "country": address.country,
        }
    if not shipping_address:
        raise APIError(
            "Provide a shipping address.",
            code="VALIDATION_ERROR",
            errors={"shipping_address": ["Required."]},
        )
    required = ("recipient_name", "phone", "line1", "city", "state", "pincode")
    missing = [field for field in required if not shipping_address.get(field)]
    if missing:
        raise APIError(
            "The shipping address is incomplete.",
            code="VALIDATION_ERROR",
            errors={field: ["Required."] for field in missing},
        )
    pincode = str(shipping_address["pincode"])
    if len(pincode) != 6 or not pincode.isdigit():
        raise APIError(
            "Enter a valid 6-digit pincode.",
            code="VALIDATION_ERROR",
            errors={"pincode": ["Enter 6 digits."]},
        )
    serviceable = settings.SERVICEABLE_PINCODES
    if serviceable and pincode not in serviceable:
        raise BusinessRuleViolation(
            "We do not deliver to this pincode yet.", code="PINCODE_UNSERVICEABLE"
        )
    return {
        "label": shipping_address.get("label", "HOME"),
        "recipient_name": shipping_address["recipient_name"],
        "phone": shipping_address["phone"],
        "line1": shipping_address["line1"],
        "line2": shipping_address.get("line2", ""),
        "landmark": shipping_address.get("landmark", ""),
        "city": shipping_address["city"],
        "state": shipping_address["state"],
        "pincode": pincode,
        "country": shipping_address.get("country", "IN"),
    }


def checkout(user, data: dict, idempotency_key: str | None = None):
    """Create a PENDING_PAYMENT order, reserve stock and open a payment intent."""
    from apps.catalogue.models import Product
    from apps.payments.models import Payment
    from apps.payments.services import create_intent_for_order

    if idempotency_key:
        existing = (
            Payment.objects.filter(idempotency_key=idempotency_key, order__isnull=False)
            .select_related("order")
            .first()
        )
        if existing:
            return existing.order, _intent_from_payment(existing)

    cart = get_cart(user=user, session_key=data.get("cart_token"))
    if cart is None or not cart.items.exists():
        raise BusinessRuleViolation("Your cart is empty.", code="CART_EMPTY")

    snapshot = _address_snapshot(user, data.get("address_id"), data.get("shipping_address"))
    contact = data.get("contact") or {}
    email = contact.get("email") or getattr(user, "email", "")
    phone = contact.get("phone") or snapshot["phone"]
    if not email:
        raise APIError(
            "Provide a contact email.",
            code="VALIDATION_ERROR",
            errors={"contact": {"email": ["Required."]}},
        )

    items = list(cart.items.select_related("product").prefetch_related("product__images"))
    product_ids = [item.product_id for item in items]

    with transaction.atomic():
        products = {
            product.id: product
            for product in Product.objects.select_for_update()
            .filter(pk__in=product_ids)
            .prefetch_related("images")
        }
        changes = []
        for item in items:
            product = products.get(item.product_id)
            if product is None or not product.is_active or product.deleted_at is not None:
                changes.append(
                    {
                        "product_id": str(item.product_id),
                        "name": item.product.name,
                        "reason": "unavailable",
                    }
                )
                continue
            current = quantize(product.effective_price)
            if current != item.added_price_snapshot:
                changes.append(
                    {
                        "product_id": str(product.id),
                        "name": product.name,
                        "reason": "price_changed",
                        "old_price": str(item.added_price_snapshot),
                        "new_price": str(current),
                    }
                )
            available = (
                product.available_stock if product.track_inventory else MAX_LINE_QUANTITY
            )
            if available < item.quantity:
                changes.append(
                    {
                        "product_id": str(product.id),
                        "name": product.name,
                        "reason": "insufficient_stock",
                        "available": available,
                    }
                )
        if changes:
            raise Conflict(
                "Your cart changed. Review the updates and try again.",
                code="CART_CHANGED",
                errors={"changes": changes},
            )

        subtotal = Decimal("0.00")
        fee_total = Decimal("0.00")
        tax_total = Decimal("0.00")
        order = Order.objects.create(
            order_number=next_number("order", "UJ"),
            customer=user if getattr(user, "is_authenticated", False) else None,
            contact_email=email,
            contact_phone=phone,
            status=Order.Status.PENDING_PAYMENT,
            payment_status=Order.PaymentStatus.UNPAID,
            subtotal=0,
            grand_total=0,
            shipping_address_snapshot=snapshot,
            customer_note=data.get("customer_note", ""),
        )

        for item in items:
            product = products[item.product_id]
            unit_price = quantize(product.effective_price)
            line_total = quantize(unit_price * item.quantity)
            fee = _line_fee(product, unit_price, item.quantity)
            gst = Decimal(str(product.gst_rate or 0))
            tax = quantize(line_total * gst / (Decimal("100") + gst)) if gst else Decimal("0.00")
            owner = _owner_profile(product)
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name_snapshot=product.name,
                sku_snapshot=product.sku,
                product_slug_snapshot=product.slug,
                unit_price_snapshot=unit_price,
                quantity=item.quantity,
                line_total=line_total,
                platform_fee_snapshot=fee,
                owner_user_id_snapshot=product.owner_id,
                owner_name_snapshot=owner.display_name if owner else "",
                gst_rate_snapshot=gst,
                image_url_snapshot=_primary_image(product),
            )
            subtotal += line_total
            fee_total += fee
            tax_total += tax
            if product.track_inventory:
                product.reserved_quantity += item.quantity
                product.save(update_fields=["reserved_quantity", "updated_at"])

        threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
        shipping = (
            Decimal("0.00")
            if subtotal >= threshold
            else Decimal(str(settings.SHIPPING_FLAT_RATE))
        )
        order.subtotal = quantize(subtotal)
        order.platform_fee_total = quantize(fee_total)
        order.tax_total = quantize(tax_total)
        order.shipping_total = quantize(shipping)
        order.grand_total = quantize(subtotal + fee_total + shipping)
        order.save(
            update_fields=[
                "subtotal",
                "platform_fee_total",
                "tax_total",
                "shipping_total",
                "grand_total",
                "updated_at",
            ]
        )
        OrderStatusHistory.objects.create(
            order=order,
            from_status="",
            to_status=Order.Status.PENDING_PAYMENT,
            note="Order created; stock reserved.",
            changed_by=user if getattr(user, "is_authenticated", False) else None,
        )
        cart.delete()

    intent = create_intent_for_order(order, idempotency_key=idempotency_key)
    audit_record(
        actor=user if getattr(user, "is_authenticated", False) else None,
        action="order.create",
        entity_type="order",
        entity_id=str(order.id),
        after={"order_number": order.order_number, "grand_total": str(order.grand_total)},
    )
    return order, intent


def _intent_from_payment(payment) -> dict:
    return {
        "id": str(payment.id),
        "payment_number": payment.payment_number,
        "status": payment.status,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "configured": bool(payment.gateway_order_id),
        "key_id": settings.RAZORPAY_KEY_ID if payment.gateway_order_id else "",
        "gateway_order_id": payment.gateway_order_id,
        "message": "Complete the payment to confirm your order.",
    }


def confirm_order(order) -> Order:
    """Commit reserved stock and open commission rows after payment capture."""
    from apps.notifications.services import notify
    from apps.payments.models import Commission

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status == Order.Status.CONFIRMED:
            return order
        if order.status != Order.Status.PENDING_PAYMENT:
            raise BusinessRuleViolation(
                "This order can no longer be confirmed.", code="PAYMENT_ALREADY_COMPLETED"
            )

        for item in order.items.select_related("product"):
            product = item.product
            if product is None:
                continue
            if product.track_inventory:
                product.reserved_quantity = max(
                    product.reserved_quantity - item.quantity, 0
                )
                product.stock_quantity = max(product.stock_quantity - item.quantity, 0)
                product.sold_count += item.quantity
                product.save(
                    update_fields=[
                        "reserved_quantity",
                        "stock_quantity",
                        "sold_count",
                        "updated_at",
                    ]
                )
            owner = _owner_profile(product)
            Commission.objects.get_or_create(
                source_type=Commission.Source.ORDER_ITEM,
                order_item=item,
                defaults={
                    "astrologer": owner,
                    "astrologer_price": item.line_total,
                    "platform_fee": item.platform_fee_snapshot,
                    "total_charged": item.line_total + item.platform_fee_snapshot,
                    "fee_rule_snapshot": {
                        "unit_price": str(item.unit_price_snapshot),
                        "quantity": item.quantity,
                    },
                    "status": Commission.Status.PENDING,
                    "earned_at": timezone.now(),
                },
            )

        order.status = Order.Status.CONFIRMED
        order.payment_status = Order.PaymentStatus.PAID
        order.placed_at = timezone.now()
        order.save(
            update_fields=["status", "payment_status", "placed_at", "updated_at"]
        )
        OrderStatusHistory.objects.create(
            order=order,
            from_status=Order.Status.PENDING_PAYMENT,
            to_status=Order.Status.CONFIRMED,
            note="Payment captured; stock committed.",
        )

    if order.customer_id:
        notify(
            order.customer,
            type="order.confirmed",
            title="Order confirmed",
            body=f"Your order {order.order_number} is confirmed. We will update you when it ships.",
            data={"order_id": str(order.id), "order_number": order.order_number},
        )
    return order


def cancel_order(order, *, actor=None, reason: str = "") -> Order:
    from apps.notifications.services import notify

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status in {Order.Status.CANCELLED, Order.Status.REFUNDED}:
            return order
        if order.status not in {
            Order.Status.PENDING_PAYMENT,
            Order.Status.CONFIRMED,
            Order.Status.PROCESSING,
            Order.Status.PACKED,
        }:
            raise BusinessRuleViolation(
                "This order can no longer be cancelled online. Please contact support.",
                code="INVALID_TRANSITION",
            )
        paid = order.payment_status == Order.PaymentStatus.PAID
        for item in order.items.select_related("product"):
            product = item.product
            if product is None or not product.track_inventory:
                continue
            if paid:
                product.stock_quantity += item.quantity
                product.sold_count = max(product.sold_count - item.quantity, 0)
            else:
                product.reserved_quantity = max(
                    product.reserved_quantity - item.quantity, 0
                )
            product.save(
                update_fields=[
                    "stock_quantity",
                    "reserved_quantity",
                    "sold_count",
                    "updated_at",
                ]
            )

        previous = order.status
        order.status = Order.Status.CANCELLED
        order.cancelled_at = timezone.now()
        order.cancel_reason = reason
        order.save(
            update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"]
        )
        OrderStatusHistory.objects.create(
            order=order,
            from_status=previous,
            to_status=Order.Status.CANCELLED,
            note=reason,
            changed_by=actor,
        )

    if order.customer_id:
        notify(
            order.customer,
            type="order.cancelled",
            title="Order cancelled",
            body=(
                f"{order.order_number} has been cancelled. "
                + ("A refund will follow if payment was captured." if paid else "")
            ),
            data={"order_id": str(order.id)},
        )
    return order


ALLOWED_TRANSITIONS = {
    Order.Status.CONFIRMED: {Order.Status.PROCESSING, Order.Status.CANCELLED},
    Order.Status.PROCESSING: {Order.Status.PACKED, Order.Status.CANCELLED},
    Order.Status.PACKED: {Order.Status.SHIPPED, Order.Status.CANCELLED},
    Order.Status.SHIPPED: {Order.Status.DELIVERED},
    Order.Status.DELIVERED: {Order.Status.RETURN_REQUESTED},
    Order.Status.RETURN_REQUESTED: {Order.Status.RETURNED},
    Order.Status.RETURNED: {Order.Status.REFUNDED},
}


def transition_order(order, new_status: str, actor=None, note: str = "") -> Order:
    from apps.notifications.services import notify

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status == new_status:
            return order
        if new_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
            raise BusinessRuleViolation(
                f"An order in {order.status} cannot move to {new_status}.",
                code="INVALID_TRANSITION",
            )
        if new_status == Order.Status.SHIPPED:
            shipment = getattr(order, "shipment", None)
            if (
                shipment is None
                or not shipment.carrier
                or not shipment.awb
                or not shipment.tracking_url
            ):
                raise BusinessRuleViolation(
                    "Add the carrier, AWB and tracking URL before shipping.",
                    code="SHIPMENT_REQUIRED",
                )
            shipment.status = Shipment.Status.DISPATCHED
            shipment.shipped_at = timezone.now()
            shipment.save(update_fields=["status", "shipped_at", "updated_at"])
        if new_status == Order.Status.DELIVERED:
            shipment = getattr(order, "shipment", None)
            if shipment is not None:
                shipment.status = Shipment.Status.DELIVERED
                shipment.delivered_at = timezone.now()
                shipment.save(update_fields=["status", "delivered_at", "updated_at"])

        previous = order.status
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
        OrderStatusHistory.objects.create(
            order=order,
            from_status=previous,
            to_status=new_status,
            note=note,
            changed_by=actor,
        )

    if order.customer_id:
        notify(
            order.customer,
            type="order.status_changed",
            title=f"Order {dict(Order.Status.choices).get(new_status, new_status)}",
            body=note or f"{order.order_number} is now {new_status.lower()}.",
            data={"order_id": str(order.id)},
        )
    return order


def create_shipment(order, data: dict, actor=None) -> Shipment:
    if order.status not in {
        Order.Status.CONFIRMED,
        Order.Status.PROCESSING,
        Order.Status.PACKED,
    }:
        raise BusinessRuleViolation(
            "Shipment details can be added before dispatch only.",
            code="INVALID_TRANSITION",
        )
    shipment, _ = Shipment.objects.update_or_create(
        order=order,
        defaults={
            "carrier": data["carrier"],
            "awb": data.get("awb", ""),
            "tracking_url": data.get("tracking_url", ""),
            "expected_delivery": data.get("expected_delivery"),
            "created_by": actor,
        },
    )
    audit_record(
        actor=actor,
        action="shipment.create",
        entity_type="order",
        entity_id=str(order.id),
        after={"carrier": shipment.carrier, "awb": shipment.awb},
    )
    return shipment


def track_order(order_number: str, contact: str) -> Order:
    order = (
        Order.objects.filter(order_number__iexact=order_number.strip())
        .select_related("shipment")
        .prefetch_related("items", "history")
        .first()
    )
    if order is None:
        raise NotFound("Order not found.")
    contact = contact.strip().lower()
    if contact not in {order.contact_email.lower(), order.contact_phone.lower()}:
        raise NotFound("Order not found.")
    return order
