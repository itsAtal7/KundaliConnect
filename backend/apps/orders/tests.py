from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Address, User
from apps.astrologers.models import AstrologerProfile
from apps.catalogue.models import Category, Product
from apps.notifications.models import Notification
from apps.payments.models import Commission, Payment
from apps.payments.services import fulfil_payment

from .models import AstrologerReview, Order

PASSWORD = "Saffron!2345"
CART_URL = "/api/v1/cart/"
CHECKOUT_URL = "/api/v1/orders/checkout/"
SHIPPING = {
    "recipient_name": "Asha Verma",
    "phone": "+919876543210",
    "line1": "12 Mahakal Marg",
    "city": "Ujjain",
    "state": "Madhya Pradesh",
    "pincode": "456001",
}


def make_user(email, role=User.Role.CUSTOMER):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=email.split("@")[0].title(),
        role=role,
        is_email_verified=True,
    )


class OrderBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user("asha@example.com")
        self.other = make_user("bob@example.com")
        self.admin = make_user("admin@example.com", role=User.Role.SUPER_ADMIN)
        self.category = Category.objects.create(name="Rudraksha", slug="rudraksha")
        self.product = Product.objects.create(
            category=self.category,
            name="5 Mukhi Rudraksha Mala",
            slug="5-mukhi-rudraksha-mala",
            sku="RUD-5M-108",
            price="1000.00",
            stock_quantity=10,
            gst_rate="5.00",
        )

    def _add(self, quantity=1, token=None, product=None):
        headers = {"HTTP_X_CART_TOKEN": token} if token else {}
        return self.client.post(
            f"{CART_URL}items/",
            {"product_id": str((product or self.product).id), "quantity": quantity},
            format="json",
            **headers,
        )

    def _checkout(self, token=None, address_id=None, contact=None):
        payload = {
            "shipping_address": SHIPPING,
            "contact": contact or {"email": "asha@example.com", "phone": "+919876543210"},
        }
        if address_id:
            payload.pop("shipping_address")
            payload["address_id"] = str(address_id)
        if token:
            payload["cart_token"] = token
        return self.client.post(CHECKOUT_URL, payload, format="json")

    def _paid_order(self):
        self.client.force_authenticate(self.customer)
        address = Address.objects.create(user=self.customer, **SHIPPING)
        self._add(quantity=2)
        response = self._checkout(address_id=address.id)
        order = Order.objects.get(pk=response.data["data"]["id"])
        fulfil_payment(
            Payment.objects.get(order=order), gateway_payment_id="pay_order_1", method="upi"
        )
        order.refresh_from_db()
        return order


class CartTests(OrderBase):
    def test_guest_cart_uses_token_and_merges_on_login(self):
        response = self._add(quantity=2)
        self.assertEqual(response.status_code, 201)
        token = response["X-Cart-Token"]
        self.assertTrue(token)
        self.assertEqual(response.data["data"]["item_count"], 2)

        fetched = self.client.get(CART_URL, HTTP_X_CART_TOKEN=token)
        self.assertEqual(fetched.data["data"]["items"][0]["quantity"], 2)

        self.client.force_authenticate(self.customer)
        merged = self.client.post(
            f"{CART_URL}merge/", {"cart_token": token}, format="json"
        )
        self.assertEqual(merged.status_code, 200)
        self.assertEqual(merged.data["data"]["item_count"], 2)

    def test_cart_rejects_more_than_available_stock(self):
        response = self._add(quantity=11)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "INSUFFICIENT_STOCK")

    def test_quantity_update_and_remove(self):
        token = self._add(quantity=1)["X-Cart-Token"]
        item_id = self.client.get(CART_URL, HTTP_X_CART_TOKEN=token).data["data"]["items"][0]["id"]
        updated = self.client.patch(
            f"{CART_URL}items/{item_id}/",
            {"quantity": 3},
            format="json",
            HTTP_X_CART_TOKEN=token,
        )
        self.assertEqual(updated.data["data"]["item_count"], 3)
        removed = self.client.delete(
            f"{CART_URL}items/{item_id}/", HTTP_X_CART_TOKEN=token
        )
        self.assertEqual(removed.data["data"]["item_count"], 0)


class CheckoutTests(OrderBase):
    def test_guest_checkout_computes_totals_and_reserves_stock(self):
        token = self._add(quantity=2)["X-Cart-Token"]
        response = self._checkout(token=token)
        self.assertEqual(response.status_code, 201, response.data)
        data = response.data["data"]
        self.assertEqual(data["subtotal"], "2000.00")
        self.assertEqual(data["platform_fee_total"], "200.00")
        self.assertEqual(data["shipping_total"], "0.00")
        self.assertEqual(data["grand_total"], "2200.00")
        self.assertEqual(data["status"], "PENDING_PAYMENT")

        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 2)
        self.assertEqual(self.product.stock_quantity, 10)
        payment = Payment.objects.get(order_id=data["id"])
        self.assertEqual(payment.purpose, Payment.Purpose.ORDER)
        self.assertEqual(str(payment.amount), "2200.00")

    def test_shipping_flat_rate_below_threshold(self):
        self.product.price = "500.00"
        self.product.save()
        token = self._add(quantity=1)["X-Cart-Token"]
        response = self._checkout(token=token)
        self.assertEqual(response.data["data"]["shipping_total"], "79.00")
        self.assertEqual(response.data["data"]["grand_total"], "629.00")

    def test_price_change_returns_409_with_diff(self):
        token = self._add(quantity=1)["X-Cart-Token"]
        self.product.price = "1100.00"
        self.product.save()
        response = self._checkout(token=token)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "CART_CHANGED")
        self.assertEqual(response.data["errors"]["changes"][0]["reason"], "price_changed")

    def test_second_buyer_cannot_reserve_the_last_unit(self):
        self.product.stock_quantity = 1
        self.product.save()
        first = self._add(quantity=1)["X-Cart-Token"]
        self.assertEqual(self._checkout(token=first).status_code, 201)
        second = self._add(quantity=1)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.data["code"], "INSUFFICIENT_STOCK")

    def test_saved_address_must_belong_to_customer(self):
        address = Address.objects.create(user=self.other, **SHIPPING)
        self.client.force_authenticate(self.customer)
        self._add(quantity=1)
        response = self._checkout(address_id=address.id)
        self.assertEqual(response.status_code, 404)


class OrderLifecycleTests(OrderBase):
    def test_payment_commits_stock_and_opens_commission(self):
        order = self._paid_order()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.product.sold_count, 2)
        item = order.items.first()
        self.assertEqual(item.product_name_snapshot, "5 Mukhi Rudraksha Mala")
        self.assertEqual(item.line_total, 2000)
        commission = Commission.objects.get(order_item=item)
        self.assertEqual(commission.source_type, Commission.Source.ORDER_ITEM)
        self.assertEqual(commission.platform_fee, 200)

    def test_cancel_unpaid_order_releases_reservation(self):
        self.client.force_authenticate(self.customer)
        address = Address.objects.create(user=self.customer, **SHIPPING)
        self._add(quantity=2)
        order = Order.objects.get(pk=self._checkout(address_id=address.id).data["data"]["id"])
        response = self.client.post(
            f"/api/v1/orders/{order.order_number}/cancel/",
            {"reason": "Changed my mind"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.product.stock_quantity, 10)

    def test_cancel_paid_order_restores_stock(self):
        order = self._paid_order()
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/v1/orders/{order.order_number}/cancel/",
            {"reason": "Out of stock"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertEqual(self.product.sold_count, 0)

    def test_other_customer_cannot_read_order(self):
        order = self._paid_order()
        self.client.force_authenticate(self.other)
        response = self.client.get(f"/api/v1/orders/{order.order_number}/")
        self.assertEqual(response.status_code, 404)

    def test_shipment_required_before_shipped_and_tracking_visible(self):
        order = self._paid_order()
        self.client.force_authenticate(self.admin)
        for new_status in ("PROCESSING", "PACKED"):
            self.client.post(
                f"/api/v1/admin/orders/{order.order_number}/status/",
                {"status": new_status},
                format="json",
            )
        blocked = self.client.post(
            f"/api/v1/admin/orders/{order.order_number}/status/",
            {"status": "SHIPPED"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 422)
        self.assertEqual(blocked.data["code"], "SHIPMENT_REQUIRED")
        shipment = self.client.post(
            f"/api/v1/admin/orders/{order.order_number}/shipment/",
            {
                "carrier": "India Post",
                "awb": "AWB123",
                "tracking_url": "https://track.example.com/AWB123",
                "expected_delivery": (timezone.localdate() + timedelta(days=4)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(shipment.status_code, 200)
        shipped = self.client.post(
            f"/api/v1/admin/orders/{order.order_number}/status/",
            {"status": "SHIPPED"},
            format="json",
        )
        self.assertEqual(shipped.status_code, 200)

        self.client.force_authenticate(None)
        tracked = self.client.post(
            "/api/v1/track-order/",
            {"order_number": order.order_number, "contact": "asha@example.com"},
            format="json",
        )
        self.assertEqual(tracked.status_code, 200)
        self.assertEqual(tracked.data["data"]["status"], "SHIPPED")
        self.assertEqual(tracked.data["data"]["shipment"]["awb"], "AWB123")

        wrong = self.client.post(
            "/api/v1/track-order/",
            {"order_number": order.order_number, "contact": "wrong@example.com"},
            format="json",
        )
        self.assertEqual(wrong.status_code, 404)

    def test_staff_manage_products_and_stock(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post(
            "/api/v1/products/",
            {
                "category": str(self.category.id),
                "name": "Rudraksha Bracelet",
                "sku": "RUD-BR-1",
                "price": "499.00",
                "stock_quantity": 5,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        slug = created.data["id"] and Product.objects.get(sku="RUD-BR-1").slug
        stock = self.client.patch(
            f"/api/v1/products/{slug}/stock/",
            {"stock_quantity": 8},
            format="json",
        )
        self.assertEqual(stock.status_code, 200)
        self.assertEqual(Product.objects.get(sku="RUD-BR-1").stock_quantity, 8)

        self.client.force_authenticate(self.customer)
        denied = self.client.post(
            "/api/v1/products/",
            {
                "category": str(self.category.id),
                "name": "Nope",
                "sku": "NOPE-1",
                "price": "10.00",
            },
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

    def test_paid_order_invoice_is_a_pdf(self):
        order = self._paid_order()
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"/api/v1/orders/{order.order_number}/invoice/")
        assert response.status_code == 200, response.content[:200]
        assert response["Content-Type"] == "application/pdf"
        assert response.content.startswith(b"%PDF-1.4")
        assert order.order_number in response["Content-Disposition"]

    def test_invoice_pdf_xref_offsets_point_at_their_objects(self):
        from .invoices import render_invoice

        order = self._paid_order()
        order = Order.objects.prefetch_related("items", "refunds").get(pk=order.pk)
        pdf = render_invoice(order)
        start = int(pdf.rsplit(b"startxref", 1)[1].split()[0])
        assert pdf[start : start + 4] == b"xref"
        entries = [
            line
            for line in pdf[start:].split(b"trailer")[0].split(b"\n")
            if line.endswith(b" n ")
        ]
        assert len(entries) >= 5
        for index, entry in enumerate(entries, start=1):
            offset = int(entry.split()[0])
            assert pdf[offset:].startswith(f"{index} 0 obj".encode()), index

    def test_unpaid_order_has_no_invoice(self):
        self.client.force_authenticate(self.customer)
        address = Address.objects.create(user=self.customer, **SHIPPING)
        self._add(quantity=1)
        order = Order.objects.get(
            pk=self._checkout(address_id=address.id).data["data"]["id"]
        )
        response = self.client.get(f"/api/v1/orders/{order.order_number}/invoice/")
        assert response.status_code == 422
        assert response.json()["code"] == "PAYMENT_REQUIRED"

    def test_others_cannot_read_the_invoice(self):
        order = self._paid_order()
        self.client.force_authenticate(self.other)
        response = self.client.get(f"/api/v1/orders/{order.order_number}/invoice/")
        assert response.status_code == 404

    def test_order_detail_exposes_refunds_and_review_flags(self):
        order = self._paid_order()
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"/api/v1/orders/{order.order_number}/")
        data = response.json()["data"]
        assert data["invoice_available"] is True
        assert data["refunds"] == []
        assert data["items"][0]["can_review"] is False
        assert data["items"][0]["review_status"] is None

    def test_address_default_is_unique(self):
        self.client.force_authenticate(self.customer)
        first = self.client.post("/api/v1/addresses/", SHIPPING, format="json")
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/v1/addresses/", {**SHIPPING, "is_default": True}, format="json"
        )
        self.assertEqual(second.status_code, 201)
        self.assertTrue(Address.objects.get(pk=second.data["id"]).is_default)
        self.assertFalse(Address.objects.get(pk=first.data["id"]).is_default)


class AstrologerReviewNotificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user("asha@example.com")
        astrologer_user = make_user("pandit@example.com", role=User.Role.ASTROLOGER)
        self.astrologer = AstrologerProfile.objects.create(
            user=astrologer_user,
            display_name="Pandit Demo",
            verification_status=AstrologerProfile.Verification.VERIFIED,
        )
        self.url = f"/api/v1/astrologers/{self.astrologer.slug}/reviews/"

    def test_a_new_review_notifies_the_astrologer(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            self.url,
            {"rating": 4, "title": "Kind", "body": "Clear reading."},
            format="json",
        )
        assert response.status_code == 201
        review = AstrologerReview.objects.get(user=self.customer)
        notification = Notification.objects.filter(
            user=self.astrologer.user, type="review.received"
        ).first()
        assert notification is not None
        assert notification.data["review_id"] == str(review.id)
        assert notification.data["astrologer_slug"] == self.astrologer.slug
        assert notification.data["rating"] == 4
        assert "4 out of 5 stars" in notification.body
        assert "Asha reviewed you" in notification.body
