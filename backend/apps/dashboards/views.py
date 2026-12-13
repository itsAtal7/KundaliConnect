"""Role dashboards (FR-ADM-01..05).

Each endpoint returns bounded aggregates plus short recent lists, so a dashboard
load is a fixed number of queries, never one per row. Conversation data is
metadata only (counts), never message bodies (OD-03).
"""
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address, User
from apps.astrologers.models import AstrologerProfile
from apps.audit.models import AuditLog
from apps.catalogue.models import Product
from apps.chat.models import Conversation
from apps.common.exceptions import PermissionDenied
from apps.common.permissions import IsAstrologerOrAdmin, IsSuperAdmin
from apps.consultations.models import ConsultationBooking
from apps.content.models import ContactEnquiry
from apps.notifications.models import Notification
from apps.orders.models import Order, ProductReview
from apps.payments.models import Payment, Refund
from apps.pooja.models import PoojaBooking

CAPTURED = [
    Payment.Status.PAID,
    Payment.Status.PARTIALLY_REFUNDED,
    Payment.Status.REFUNDED,
]
RECENT = 8


def _money(value) -> str:
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


def _status_counts(queryset, field="status") -> dict:
    return {
        row[field]: row["count"]
        for row in queryset.values(field).annotate(count=Count("id"))
    }


def _order_row(order) -> dict:
    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "payment_status": order.payment_status,
        "grand_total": str(order.grand_total),
        "placed_at": order.placed_at,
    }


def _booking_row(booking) -> dict:
    return {
        "id": str(booking.id),
        "booking_number": booking.booking_number,
        "service": booking.service_title_snapshot,
        "astrologer": booking.astrologer.display_name,
        "status": booking.status,
        "starts_at": booking.starts_at,
        "total_amount": str(booking.total_amount),
    }


def _pooja_row(booking) -> dict:
    return {
        "id": str(booking.id),
        "booking_number": booking.booking_number,
        "service": booking.service_name_snapshot,
        "status": booking.status,
        "preferred_date": booking.preferred_date,
        "confirmed_date": booking.confirmed_date,
        "total_amount": str(booking.total_amount),
    }


def _payment_row(payment) -> dict:
    return {
        "id": str(payment.id),
        "payment_number": payment.payment_number,
        "purpose": payment.purpose,
        "status": payment.status,
        "amount": str(payment.amount),
        "method": payment.method,
        "created_at": payment.created_at,
    }


class AdminDashboardView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        now = timezone.now()
        orders = Order.objects.all()
        bookings = ConsultationBooking.objects.all()
        poojas = PoojaBooking.objects.all()
        payments = Payment.objects.all()
        refunds = Refund.objects.all()

        captured = payments.filter(status__in=CAPTURED).aggregate(
            total=Sum("amount")
        )["total"]
        refunded = refunds.filter(status=Refund.Status.PROCESSED).aggregate(
            total=Sum("amount")
        )["total"]

        product_qs = Product.objects.filter(is_active=True, deleted_at__isnull=True)
        low_stock = product_qs.filter(
            track_inventory=True, stock_quantity__lte=5
        ).count()
        astrologers = AstrologerProfile.objects.all()

        recent_orders = list(
            orders.select_related("customer").order_by("-created_at")[:RECENT]
        )
        recent_bookings = list(
            bookings.select_related("astrologer", "customer").order_by("-created_at")[
                :RECENT
            ]
        )
        recent_poojas = list(
            poojas.order_by("-created_at")[:RECENT]
        )
        recent_payments = list(payments.order_by("-created_at")[:RECENT])
        recent_audit = list(
            AuditLog.objects.select_related("actor").order_by("-created_at")[:RECENT]
        )

        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "role": "SUPER_ADMIN",
                    "generated_at": now,
                    "orders": {
                        "total": orders.count(),
                        "by_status": _status_counts(orders),
                        "awaiting_payment": orders.filter(
                            status=Order.Status.PENDING_PAYMENT
                        ).count(),
                        "open": orders.filter(
                            status__in=[
                                Order.Status.CONFIRMED,
                                Order.Status.PROCESSING,
                                Order.Status.PACKED,
                                Order.Status.SHIPPED,
                            ]
                        ).count(),
                    },
                    "consultations": {
                        "total": bookings.count(),
                        "by_status": _status_counts(bookings),
                        "upcoming": bookings.filter(
                            status=ConsultationBooking.Status.CONFIRMED,
                            starts_at__gte=now,
                        ).count(),
                    },
                    "pooja": {
                        "total": poojas.count(),
                        "by_status": _status_counts(poojas),
                        "upcoming": poojas.filter(
                            status__in=[
                                PoojaBooking.Status.CONFIRMED,
                                PoojaBooking.Status.SCHEDULED,
                            ],
                            preferred_date__gte=now.date(),
                        ).count(),
                    },
                    "payments": {
                        "captured": _money(captured),
                        "refunded": _money(refunded),
                        "net": _money(Decimal(captured or 0) - Decimal(refunded or 0)),
                        "by_status": _status_counts(payments),
                    },
                    "catalogue": {
                        "products": product_qs.count(),
                        "low_stock": low_stock,
                        "astrologers": astrologers.count(),
                        "pending_astrologers": astrologers.filter(
                            verification_status=AstrologerProfile.Verification.PENDING
                        ).count(),
                        "customers": User.objects.filter(
                            role=User.Role.CUSTOMER
                        ).count(),
                    },
                    "reviews": {
                        "pending": ProductReview.objects.filter(
                            status=ProductReview.Status.PENDING
                        ).count(),
                        "approved": ProductReview.objects.filter(
                            status=ProductReview.Status.APPROVED
                        ).count(),
                    },
                    "enquiries": {
                        "new": ContactEnquiry.objects.filter(
                            status=ContactEnquiry.Status.NEW
                        ).count(),
                    },
                    "conversations": {
                        "active": Conversation.objects.filter(
                            last_message_at__gte=now - timezone.timedelta(days=7)
                        ).count(),
                    },
                    "recent_orders": [_order_row(order) for order in recent_orders],
                    "recent_consultations": [
                        _booking_row(booking) for booking in recent_bookings
                    ],
                    "recent_pooja": [_pooja_row(booking) for booking in recent_poojas],
                    "recent_payments": [
                        _payment_row(payment) for payment in recent_payments
                    ],
                    "recent_audit": [
                        {
                            "id": str(entry.id),
                            "action": entry.action,
                            "entity_type": entry.entity_type,
                            "actor": entry.actor.email if entry.actor else None,
                            "created_at": entry.created_at,
                        }
                        for entry in recent_audit
                    ],
                },
            }
        )


class AstrologerView(APIView):
    permission_classes = [IsAstrologerOrAdmin]

    def get(self, request):
        profile = (
            AstrologerProfile.objects.filter(user=request.user)
            .select_related("user")
            .first()
        )
        if profile is None:
            raise PermissionDenied("Create your astrologer profile first.")

        now = timezone.now()
        bookings = ConsultationBooking.objects.filter(astrologer=profile)
        orders = Order.objects.all()
        poojas = PoojaBooking.objects.all()
        conversations = Conversation.objects.filter(astrologer=profile)
        products = Product.objects.filter(is_active=True, deleted_at__isnull=True)

        recent_orders = list(orders.order_by("-created_at")[:RECENT])
        recent_bookings = list(
            bookings.select_related("astrologer", "customer").order_by(
                "-created_at"
            )[:RECENT]
        )
        recent_poojas = list(poojas.order_by("-created_at")[:RECENT])
        recent_messages = list(
            conversations.select_related("customer").order_by("-last_message_at")[
                :RECENT
            ]
        )

        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "role": "ASTROLOGER",
                    "generated_at": now,
                    "profile": {
                        "id": str(profile.id),
                        "display_name": profile.display_name,
                        "slug": profile.slug,
                        "verification_status": profile.verification_status,
                        "is_accepting_bookings": profile.is_accepting_bookings,
                        "rating_avg": str(profile.rating_avg)
                        if profile.rating_avg is not None
                        else None,
                        "rating_count": profile.rating_count,
                    },
                    "consultations": {
                        "total": bookings.count(),
                        "upcoming": bookings.filter(
                            status=ConsultationBooking.Status.CONFIRMED,
                            starts_at__gte=now,
                        ).count(),
                        "completed": bookings.filter(
                            status=ConsultationBooking.Status.COMPLETED
                        ).count(),
                        "by_status": _status_counts(bookings),
                    },
                    "orders": {
                        "total": orders.count(),
                        "open": orders.filter(
                            status__in=[
                                Order.Status.CONFIRMED,
                                Order.Status.PROCESSING,
                                Order.Status.PACKED,
                                Order.Status.SHIPPED,
                            ]
                        ).count(),
                    },
                    "pooja": {
                        "total": poojas.count(),
                        "upcoming": poojas.filter(
                            status__in=[
                                PoojaBooking.Status.CONFIRMED,
                                PoojaBooking.Status.SCHEDULED,
                            ],
                            preferred_date__gte=now.date(),
                        ).count(),
                    },
                    "catalogue": {
                        "products": products.count(),
                        "low_stock": products.filter(
                            track_inventory=True, stock_quantity__lte=5
                        ).count(),
                    },
                    "messages": {
                        "conversations": conversations.count(),
                        "unread": conversations.aggregate(
                            total=Sum("astrologer_unread_count")
                        )["total"]
                        or 0,
                    },
                    "reviews": {
                        "pending": ProductReview.objects.filter(
                            status=ProductReview.Status.PENDING
                        ).count(),
                    },
                    "recent_orders": [_order_row(order) for order in recent_orders],
                    "recent_consultations": [
                        _booking_row(booking) for booking in recent_bookings
                    ],
                    "recent_pooja": [_pooja_row(booking) for booking in recent_poojas],
                    "recent_conversations": [
                        {
                            "id": str(conversation.id),
                            "customer": conversation.customer.full_name,
                            "subject": conversation.subject,
                            "unread": conversation.astrologer_unread_count,
                            "last_message_at": conversation.last_message_at,
                        }
                        for conversation in recent_messages
                    ],
                },
            }
        )


class CustomerDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role != User.Role.CUSTOMER:
            raise PermissionDenied("This dashboard is for customers.")

        now = timezone.now()
        orders = Order.objects.filter(customer=user)
        bookings = ConsultationBooking.objects.filter(customer=user)
        poojas = PoojaBooking.objects.filter(customer=user)
        payments = Payment.objects.filter(user=user)
        conversations = Conversation.objects.filter(customer=user)

        captured = payments.filter(status__in=CAPTURED).aggregate(
            total=Sum("amount")
        )["total"]
        refunded = Refund.objects.filter(
            payment__user=user, status=Refund.Status.PROCESSED
        ).aggregate(total=Sum("amount"))["total"]

        recent_orders = list(orders.order_by("-created_at")[:RECENT])
        recent_bookings = list(
            bookings.select_related("astrologer").order_by("-created_at")[:RECENT]
        )
        recent_poojas = list(poojas.order_by("-created_at")[:RECENT])
        recent_notifications = list(
            Notification.objects.filter(user=user).order_by("-created_at")[:RECENT]
        )

        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "role": "CUSTOMER",
                    "generated_at": now,
                    "profile": {
                        "id": str(user.id),
                        "full_name": user.full_name,
                        "email": user.email,
                        "phone": user.phone,
                        "is_email_verified": user.is_email_verified,
                    },
                    "orders": {
                        "total": orders.count(),
                        "active": orders.filter(
                            status__in=[
                                Order.Status.CONFIRMED,
                                Order.Status.PROCESSING,
                                Order.Status.PACKED,
                                Order.Status.SHIPPED,
                            ]
                        ).count(),
                        "delivered": orders.filter(
                            status=Order.Status.DELIVERED
                        ).count(),
                        "awaiting_payment": orders.filter(
                            status=Order.Status.PENDING_PAYMENT
                        ).count(),
                    },
                    "consultations": {
                        "total": bookings.count(),
                        "upcoming": bookings.filter(
                            status=ConsultationBooking.Status.CONFIRMED,
                            starts_at__gte=now,
                        ).count(),
                        "completed": bookings.filter(
                            status=ConsultationBooking.Status.COMPLETED
                        ).count(),
                    },
                    "pooja": {
                        "total": poojas.count(),
                        "upcoming": poojas.filter(
                            status__in=[
                                PoojaBooking.Status.CONFIRMED,
                                PoojaBooking.Status.SCHEDULED,
                            ],
                            preferred_date__gte=now.date(),
                        ).count(),
                        "completed": poojas.filter(
                            status=PoojaBooking.Status.COMPLETED
                        ).count(),
                    },
                    "payments": {
                        "captured": _money(captured),
                        "refunded": _money(refunded),
                    },
                    "messages": {
                        "conversations": conversations.count(),
                        "unread": conversations.aggregate(
                            total=Sum("customer_unread_count")
                        )["total"]
                        or 0,
                    },
                    "notifications": {
                        "unread": Notification.objects.filter(
                            user=user, is_read=False
                        ).count(),
                    },
                    "addresses": {
                        "count": Address.objects.filter(user=user).count(),
                    },
                    "recent_orders": [_order_row(order) for order in recent_orders],
                    "recent_consultations": [
                        _booking_row(booking) for booking in recent_bookings
                    ],
                    "recent_pooja": [_pooja_row(booking) for booking in recent_poojas],
                    "recent_notifications": [
                        {
                            "id": str(item.id),
                            "type": item.type,
                            "title": item.title,
                            "is_read": item.is_read,
                            "created_at": item.created_at,
                        }
                        for item in recent_notifications
                    ],
                },
            }
        )
