"""Shared fixtures for the consolidated PERMISSIONS.md §9 test suite."""
from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.catalogue.models import Category, Product
from apps.consultations.models import (
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
)
from apps.orders.models import Order, OrderItem
from apps.payments.models import Payment
from apps.pooja.models import PoojaBooking, PoojaCategory, PoojaService

PASSWORD = "Saffron!2345"
CONTACT_PHONE = "+919876543210"


def make_user(email, role=User.Role.CUSTOMER, name="User"):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=name,
        role=role,
        is_email_verified=True,
    )


def make_astrologer(email, name="Pandit"):
    user = make_user(email, User.Role.ASTROLOGER, name)
    profile = AstrologerProfile.objects.create(
        user=user,
        display_name=name,
        verification_status=AstrologerProfile.Verification.VERIFIED,
    )
    return profile


def make_category(slug="rudraksha", name="Rudraksha"):
    category, _ = Category.objects.get_or_create(slug=slug, defaults={"name": name})
    return category


def make_product(owner, *, name="5 Mukhi Mala", sku="RUD-1", price="1000.00"):
    return Product.objects.create(
        category=make_category(),
        name=name,
        sku=sku,
        price=price,
        stock_quantity=5,
        owner=owner,
    )


def make_order(customer, product, *, number="UJ-2026-000001"):
    order = Order.objects.create(
        order_number=number,
        customer=customer,
        contact_email=customer.email,
        contact_phone=CONTACT_PHONE,
        status=Order.Status.CONFIRMED,
        payment_status=Order.PaymentStatus.PAID,
        subtotal="1000.00",
        platform_fee_total="100.00",
        grand_total="1100.00",
        shipping_address_snapshot={"recipient_name": customer.full_name},
        placed_at=timezone.now(),
    )
    OrderItem.objects.create(
        order=order,
        product=product,
        product_name_snapshot=product.name,
        sku_snapshot=product.sku,
        product_slug_snapshot=product.slug,
        unit_price_snapshot="1000.00",
        quantity=1,
        line_total="1000.00",
        platform_fee_snapshot="100.00",
    )
    return order


def make_payment(customer, order, *, number="PAY-2026-000001"):
    return Payment.objects.create(
        payment_number=number,
        user=customer,
        purpose=Payment.Purpose.ORDER,
        order=order,
        amount="1100.00",
        status=Payment.Status.PAID,
    )


def make_booking(customer, astrologer, *, number="CONS-2026-000001", price="1000.00"):
    category, _ = ConsultationCategory.objects.get_or_create(
        slug="career", defaults={"name": "Career"}
    )
    service = ConsultationService.objects.create(
        astrologer=astrologer,
        category=category,
        title="Career Reading",
        mode="VIDEO",
        duration_minutes=45,
        price=price,
    )
    starts_at = timezone.now() + timedelta(days=2)
    return ConsultationBooking.objects.create(
        booking_number=number,
        customer=customer,
        astrologer=astrologer,
        service=service,
        category_name_snapshot="Career",
        service_title_snapshot="Career Reading",
        mode="VIDEO",
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=45),
        astrologer_price_snapshot=price,
        total_amount=price,
        contact_name=customer.full_name,
        contact_email=customer.email,
        contact_whatsapp=CONTACT_PHONE,
        status=ConsultationBooking.Status.CONFIRMED,
    )


def make_pooja_service(owner, *, name="Graha Shanti", price="2100.00"):
    category, _ = PoojaCategory.objects.get_or_create(
        slug="graha", defaults={"name": "Graha"}
    )
    return PoojaService.objects.create(
        category=category, name=name, price=price, owner=owner
    )


def make_pooja_booking(customer, service, *, number="POOJA-2026-000001"):
    return PoojaBooking.objects.create(
        booking_number=number,
        customer=customer,
        service=service,
        service_name_snapshot=service.name,
        category_name_snapshot=service.category.name,
        astrologer_price_snapshot=str(service.price),
        platform_fee_snapshot="210.00",
        total_amount=str(service.price),
        preferred_date=timezone.localdate() + timedelta(days=5),
        contact_name=customer.full_name,
        contact_whatsapp=CONTACT_PHONE,
        contact_email=customer.email,
        status=PoojaBooking.Status.CONFIRMED,
    )
