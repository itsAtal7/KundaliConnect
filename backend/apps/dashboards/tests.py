from datetime import timedelta
from decimal import Decimal

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Address, User
from apps.astrologers.models import AstrologerProfile
from apps.catalogue.models import Category, Product
from apps.chat.models import Conversation
from apps.consultations.models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
)
from apps.notifications.models import Notification
from apps.orders.models import Order, OrderItem, ProductReview
from apps.payments.models import Payment
from apps.pooja.models import PoojaBooking, PoojaCategory, PoojaService

PASSWORD = "Saffron!2345"


def make_user(email, role=User.Role.CUSTOMER, name="User"):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=name,
        role=role,
        is_email_verified=True,
    )


class DashboardBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user("admin@example.com", User.Role.SUPER_ADMIN, "Admin")
        self.customer = make_user("asha@example.com", User.Role.CUSTOMER, "Asha Verma")
        self.other = make_user("bob@example.com", User.Role.CUSTOMER, "Bob")
        self.astro_user = make_user("ravi@example.com", User.Role.ASTROLOGER, "Pandit Ravi")
        self.astrologer = AstrologerProfile.objects.create(
            user=self.astro_user,
            display_name="Pandit Ravi",
            verification_status=AstrologerProfile.Verification.VERIFIED,
            rating_avg=Decimal("4.50"),
            rating_count=2,
        )

        category = Category.objects.create(name="Rudraksha", slug="rudraksha")
        self.product = Product.objects.create(
            category=category,
            name="5 Mukhi Mala",
            slug="5-mukhi-mala",
            sku="RUD-1",
            price="1000.00",
            stock_quantity=3,
        )

        cons_category = ConsultationCategory.objects.create(name="Career", slug="career")
        self.service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=cons_category,
            title="Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
        )
        self.booking = ConsultationBooking.objects.create(
            booking_number="CONS-2026-000001",
            customer=self.customer,
            astrologer=self.astrologer,
            service=self.service,
            category_name_snapshot="Career",
            service_title_snapshot="Career Reading",
            mode="VIDEO",
            starts_at=timezone.now() + timedelta(days=2),
            ends_at=timezone.now() + timedelta(days=2, minutes=45),
            astrologer_price_snapshot="1000.00",
            platform_fee_snapshot="100.00",
            total_amount="1100.00",
            contact_name="Asha",
            contact_email="asha@example.com",
            contact_whatsapp="+919876543210",
            status=ConsultationBooking.Status.CONFIRMED,
        )

        pooja_category = PoojaCategory.objects.create(name="Graha", slug="graha")
        pooja_service = PoojaService.objects.create(
            category=pooja_category,
            name="Graha Shanti",
            slug="graha-shanti",
            price="2100.00",
        )
        self.pooja = PoojaBooking.objects.create(
            booking_number="POOJA-2026-000001",
            customer=self.customer,
            service=pooja_service,
            service_name_snapshot="Graha Shanti",
            category_name_snapshot="Graha",
            astrologer_price_snapshot="2100.00",
            platform_fee_snapshot="210.00",
            total_amount="2310.00",
            preferred_date=timezone.localdate() + timedelta(days=5),
            contact_name="Asha",
            contact_whatsapp="+919876543210",
            contact_email="asha@example.com",
            status=PoojaBooking.Status.CONFIRMED,
        )

        self.order = Order.objects.create(
            order_number="UJ-2026-000001",
            customer=self.customer,
            contact_email="asha@example.com",
            contact_phone="+919876543210",
            status=Order.Status.CONFIRMED,
            payment_status=Order.PaymentStatus.PAID,
            subtotal="1000.00",
            platform_fee_total="100.00",
            grand_total="1100.00",
            shipping_address_snapshot={"recipient_name": "Asha"},
            placed_at=timezone.now(),
        )
        self.item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.product.sku,
            product_slug_snapshot=self.product.slug,
            unit_price_snapshot="1000.00",
            quantity=1,
            line_total="1000.00",
            platform_fee_snapshot="100.00",
        )
        self.payment = Payment.objects.create(
            payment_number="PAY-2026-000001",
            user=self.customer,
            purpose=Payment.Purpose.ORDER,
            order=self.order,
            amount="1100.00",
            status=Payment.Status.PAID,
        )
        ProductReview.objects.create(
            product=self.product,
            user=self.customer,
            order_item=self.item,
            rating=5,
            body="Excellent beads.",
        )
        self.conversation = Conversation.objects.create(
            customer=self.customer,
            astrologer=self.astrologer,
            consultation_booking=self.booking,
            subject="Career Reading",
            last_message_at=timezone.now(),
            customer_unread_count=2,
            astrologer_unread_count=1,
        )
        Address.objects.create(
            user=self.customer,
            recipient_name="Asha",
            phone="+919876543210",
            line1="12 Mahakal Marg",
            city="Ujjain",
            state="MP",
            pincode="456001",
        )
        Notification.objects.create(user=self.customer, type="order.confirmed", title="Confirmed")


class DashboardScopeTests(DashboardBase):
    def test_admin_dashboard_has_kpis_and_no_message_bodies(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/dashboard/admin/")
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["role"] == "SUPER_ADMIN"
        assert data["orders"]["total"] == 1
        assert data["payments"]["captured"] == "1100.00"
        assert data["catalogue"]["low_stock"] == 1
        assert data["reviews"]["pending"] == 1
        assert data["conversations"]["active"] == 1
        assert len(data["recent_orders"]) == 1
        serialized = str(data)
        assert "Excellent beads" not in serialized
        assert "+919876543210" not in serialized

    def test_admin_dashboard_is_admin_only(self):
        for user in (self.customer, self.astro_user):
            self.client.force_authenticate(user)
            assert self.client.get("/api/v1/dashboard/admin/").status_code == 403

    def test_astrologer_dashboard_shows_own_and_shared_rows(self):
        self.client.force_authenticate(self.astro_user)
        response = self.client.get("/api/v1/dashboard/astrologer/")
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["role"] == "ASTROLOGER"
        assert data["consultations"]["total"] == 1
        assert data["consultations"]["upcoming"] == 1
        assert data["orders"]["total"] == 1
        assert data["pooja"]["total"] == 1
        assert data["messages"]["unread"] == 1
        assert data["profile"]["display_name"] == "Pandit Ravi"

    def test_astrologer_dashboard_requires_a_profile(self):
        self.client.force_authenticate(self.customer)
        assert self.client.get("/api/v1/dashboard/astrologer/").status_code == 403

    def test_customer_dashboard_is_scoped_to_the_customer(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/v1/dashboard/customer/")
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["orders"]["total"] == 1
        assert data["messages"]["unread"] == 2
        assert data["addresses"]["count"] == 1
        assert data["payments"]["captured"] == "1100.00"

        self.client.force_authenticate(self.other)
        other = self.client.get("/api/v1/dashboard/customer/").json()["data"]
        assert other["orders"]["total"] == 0
        assert other["recent_orders"] == []
        assert other["consultations"]["total"] == 0

    def test_customer_dashboard_rejects_staff_roles(self):
        for user in (self.admin, self.astro_user):
            self.client.force_authenticate(user)
            assert self.client.get("/api/v1/dashboard/customer/").status_code == 403

    def test_dashboard_query_count_is_bounded(self):
        self.client.force_authenticate(self.admin)
        with CaptureQueriesContext(connection) as context:
            response = self.client.get("/api/v1/dashboard/admin/")
        assert response.status_code == 200
        assert len(context.captured_queries) <= 40, len(context.captured_queries)
