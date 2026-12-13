"""Pooja booking lifecycle (BR-045, BR-050).

Pooja services and bookings are shared by the Super Admin and every astrologer
(OD-01 = C): any staff member may confirm dates, assign practitioners and publish
proof. Ownership is recorded only for reporting.
"""
import json
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.common.encryption import decrypt, encrypt
from apps.common.exceptions import APIError, BusinessRuleViolation, NotFound
from apps.common.sequences import next_number

from .models import PoojaBooking, PoojaBookingUpdate, PoojaService
from .proofs import proof_download_path

MONEY = Decimal("0.01")


def quantize(value) -> Decimal:
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def create_booking(customer, validated_data) -> tuple[PoojaBooking, dict]:
    """Create a PENDING_PAYMENT pooja booking and its Razorpay intent."""
    service = (
        PoojaService.objects.select_related("category")
        .filter(pk=validated_data["service_id"], is_active=True, deleted_at__isnull=True)
        .first()
    )
    if service is None:
        raise NotFound("Pooja service not found.")

    birth = validated_data.get("birth_details") or {}
    sankalp = validated_data["sankalp_details"]
    contact = validated_data["contact"]

    # A pooja offered by an astrologer is booked with that astrologer.
    from apps.astrologers.models import AstrologerProfile

    assigned_astrologer = (
        AstrologerProfile.objects.filter(user_id=service.owner_id).first()
        if service.owner_id
        else None
    )

    from apps.payments.services import create_intent_for_pooja, resolve_platform_fee

    price = quantize(service.effective_price)
    fee, rule_snapshot = resolve_platform_fee(price)

    booking = PoojaBooking.objects.create(
        booking_number=next_number("pooja_booking", "POOJA"),
        customer=customer,
        service=service,
        service_name_snapshot=service.name,
        category_name_snapshot=service.category.name,
        astrologer_price_snapshot=price,
        platform_fee_snapshot=fee,
        total_amount=price + fee,
        preferred_date=validated_data["preferred_date"],
        venue=service.performed_at,
        sankalp_details={
            "devotee_name": sankalp["devotee_name"],
            "gotra": sankalp.get("gotra", ""),
        },
        birth_details_encrypted=(
            encrypt(json.dumps(birth, default=str)) if birth else ""
        ),
        special_instructions=validated_data.get("special_instructions", ""),
        contact_name=contact["name"],
        contact_whatsapp=contact["whatsapp"],
        contact_email=contact["email"],
        status=PoojaBooking.Status.PENDING_PAYMENT,
        assigned_astrologer=assigned_astrologer,
    )
    payment_intent = create_intent_for_pooja(booking)

    audit_record(
        actor=customer,
        action="pooja.create",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        after={
            "booking_number": booking.booking_number,
            "total_amount": str(booking.total_amount),
            "fee_rule": rule_snapshot,
        },
    )
    return booking, payment_intent


def confirm_booking(booking) -> PoojaBooking:
    """Idempotently confirm a paid pooja booking and open its commission row."""
    from apps.notifications.services import (
        notify,
        notify_admins,
        notify_astrologers,
    )
    from apps.payments.models import Commission

    with transaction.atomic():
        booking = PoojaBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == PoojaBooking.Status.CONFIRMED:
            return booking
        if booking.status != PoojaBooking.Status.PENDING_PAYMENT:
            raise BusinessRuleViolation(
                "This pooja booking can no longer be confirmed.",
                code="PAYMENT_ALREADY_COMPLETED",
            )

        booking.status = PoojaBooking.Status.CONFIRMED
        booking.save(update_fields=["status", "updated_at"])

        Commission.objects.get_or_create(
            source_type=Commission.Source.POOJA,
            pooja_booking=booking,
            defaults={
                "astrologer": booking.assigned_astrologer,
                "astrologer_price": booking.astrologer_price_snapshot,
                "platform_fee": booking.platform_fee_snapshot,
                "total_charged": booking.total_amount,
                "fee_rule_snapshot": {
                    "astrologer_price": str(booking.astrologer_price_snapshot),
                    "platform_fee": str(booking.platform_fee_snapshot),
                },
                "status": Commission.Status.PENDING,
                "earned_at": timezone.now(),
            },
        )

        PoojaBookingUpdate.objects.create(
            booking=booking,
            status_snapshot=booking.status,
            title="Booking confirmed",
            note=(
                "Payment received. We will confirm the muhurat and the date with you "
                "shortly."
            ),
            created_by=None,
        )

    audit_record(
        actor=None,
        action="pooja.status_change",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        after={"status": booking.status, "booking_number": booking.booking_number},
    )

    notify(
        booking.customer,
        type="pooja.confirmed",
        title="Pooja booking confirmed",
        body=(
            f"Your booking {booking.booking_number} for {booking.service_name_snapshot} "
            "is confirmed. We will confirm the muhurat date with you."
        ),
        data={"pooja_booking_id": str(booking.id)},
    )
    notify_admins(
        type="pooja.new",
        title="New paid pooja booking",
        body=f"{booking.booking_number} · {booking.service_name_snapshot}",
        data={"pooja_booking_id": str(booking.id)},
    )
    notify_astrologers(
        type="pooja.new",
        title="New pooja booking",
        body=(
            f"{booking.booking_number} · {booking.service_name_snapshot} · "
            f"preferred {booking.preferred_date}"
        ),
        data={"pooja_booking_id": str(booking.id)},
        email=False,
        whatsapp=False,
    )
    return booking


ALLOWED_TRANSITIONS = {
    PoojaBooking.Status.CONFIRMED: {
        PoojaBooking.Status.SCHEDULED,
        PoojaBooking.Status.CANCELLED,
    },
    PoojaBooking.Status.SCHEDULED: {
        PoojaBooking.Status.IN_PROGRESS,
        PoojaBooking.Status.COMPLETED,
        PoojaBooking.Status.CANCELLED,
    },
    PoojaBooking.Status.IN_PROGRESS: {
        PoojaBooking.Status.COMPLETED,
        PoojaBooking.Status.CANCELLED,
    },
}


def transition_booking(
    booking,
    new_status: str,
    actor,
    *,
    note: str = "",
    confirmed_date: date | None = None,
    venue: str = "",
) -> PoojaBooking:
    """Move a pooja booking through its allowlisted lifecycle and log a timeline entry."""
    from apps.notifications.services import notify

    with transaction.atomic():
        booking = PoojaBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == new_status:
            return booking
        allowed = ALLOWED_TRANSITIONS.get(booking.status, set())
        if new_status not in allowed:
            raise BusinessRuleViolation(
                f"A {booking.status} pooja booking cannot move to {new_status}.",
                code="INVALID_TRANSITION",
            )
        if new_status == PoojaBooking.Status.SCHEDULED:
            chosen = confirmed_date or booking.confirmed_date
            if chosen is None:
                raise BusinessRuleViolation(
                    "Confirm the muhurat date before scheduling this pooja.",
                    code="CONFIRMED_DATE_REQUIRED",
                )
            if chosen < timezone.localdate():
                raise BusinessRuleViolation(
                    "The confirmed date cannot be in the past.",
                    code="VALIDATION_ERROR",
                )
            booking.confirmed_date = chosen
            if venue:
                booking.venue = venue

        previous = booking.status
        booking.status = new_status
        if new_status == PoojaBooking.Status.COMPLETED:
            booking.completed_at = timezone.now()
        booking.save(
            update_fields=[
                "status",
                "confirmed_date",
                "venue",
                "completed_at",
                "updated_at",
            ]
        )

        label = dict(PoojaBooking.Status.choices).get(new_status, new_status)
        PoojaBookingUpdate.objects.create(
            booking=booking,
            status_snapshot=new_status,
            title=f"Status: {label}",
            note=note,
            created_by=actor,
        )

    audit_record(
        actor=actor,
        action="pooja.status_change",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        before={"status": previous},
        after={"status": new_status, "note": note},
    )
    notify(
        booking.customer,
        type="pooja.status_changed",
        title=f"Pooja booking: {label}",
        body=note or f"{booking.booking_number} is now {label.lower()}.",
        data={"pooja_booking_id": str(booking.id)},
    )
    return booking


def assign_practitioner(booking, astrologer) -> PoojaBooking:
    """Assign any astrologer to any pooja booking (shared management)."""
    from apps.notifications.services import notify

    previous = booking.assigned_astrologer
    booking.assigned_astrologer = astrologer
    booking.save(update_fields=["assigned_astrologer", "updated_at"])
    PoojaBookingUpdate.objects.create(
        booking=booking,
        status_snapshot=booking.status,
        title="Practitioner assigned",
        note=f"{astrologer.display_name} will coordinate this pooja.",
        created_by=None,
    )
    audit_record(
        actor=None,
        action="pooja.assign",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        before={"astrologer": str(previous.id) if previous else None},
        after={"astrologer": str(astrologer.id)},
    )
    notify(
        astrologer.user,
        type="pooja.assigned",
        title="Pooja booking assigned",
        body=f"{booking.booking_number} · {booking.service_name_snapshot}",
        data={"pooja_booking_id": str(booking.id)},
    )
    return booking


def cancel_booking(booking, *, actor, reason: str = "", enforce_window: bool = True):
    """Cancel a pooja booking; customer cancellations close near the confirmed date."""
    from apps.notifications.services import notify

    with transaction.atomic():
        booking = PoojaBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status in {
            PoojaBooking.Status.CANCELLED,
            PoojaBooking.Status.REFUNDED,
        }:
            return booking
        if booking.status not in {
            PoojaBooking.Status.PENDING_PAYMENT,
            PoojaBooking.Status.CONFIRMED,
            PoojaBooking.Status.SCHEDULED,
        }:
            raise BusinessRuleViolation(
                "This pooja can no longer be cancelled online. Please contact support.",
                code="INVALID_TRANSITION",
            )
        reference = booking.confirmed_date or booking.preferred_date
        if (
            enforce_window
            and actor is not None
            and actor.id == booking.customer_id
            and reference - timezone.localdate()
            < timedelta(hours=settings.POOJA_CANCEL_HOURS)
        ):
            raise BusinessRuleViolation(
                "Cancellations close "
                f"{settings.POOJA_CANCEL_HOURS} hours before the pooja date. "
                "Please contact support.",
                code="CANCEL_WINDOW_CLOSED",
            )

        previous = booking.status
        booking.status = PoojaBooking.Status.CANCELLED
        booking.cancel_reason = reason
        booking.cancelled_by = actor
        booking.cancelled_at = timezone.now()
        booking.save(
            update_fields=[
                "status",
                "cancel_reason",
                "cancelled_by",
                "cancelled_at",
                "updated_at",
            ]
        )
        PoojaBookingUpdate.objects.create(
            booking=booking,
            status_snapshot=booking.status,
            title="Booking cancelled",
            note=reason,
            created_by=actor,
        )

    audit_record(
        actor=actor,
        action="pooja.cancel",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        before={"status": previous},
        after={"status": booking.status, "reason": reason},
    )
    notify(
        booking.customer,
        type="pooja.cancelled",
        title="Pooja booking cancelled",
        body=(
            f"{booking.booking_number} has been cancelled. "
            "If a payment was captured, our team will contact you about a refund."
        ),
        data={"pooja_booking_id": str(booking.id)},
    )
    return booking


def publish_update(booking, *, actor, title: str, note: str = "", proof=None):
    """Publish a customer-visible proof/status update (private media)."""
    from apps.notifications.services import notify

    update = PoojaBookingUpdate.objects.create(
        booking=booking,
        status_snapshot=booking.status,
        title=title,
        note=note,
        created_by=actor,
    )
    if proof is not None:
        update.proof_file = proof
        update.proof_original_name = proof.name[:255]
        update.save(update_fields=["proof_file", "proof_original_name", "updated_at"])

    audit_record(
        actor=actor,
        action="pooja.proof_publish",
        entity_type="pooja_booking",
        entity_id=str(booking.id),
        after={"update_id": str(update.id), "proof": bool(proof)},
    )
    notify(
        booking.customer,
        type="pooja.update",
        title=title,
        body=note or f"There is a new update on {booking.booking_number}.",
        data={
            "pooja_booking_id": str(booking.id),
            "proof_url": proof_download_path(update) if proof else "",
        },
    )
    return update


def reveal_birth_details(booking) -> dict:
    if not booking.birth_details_encrypted:
        return {}
    try:
        return json.loads(decrypt(booking.birth_details_encrypted))
    except (ValueError, TypeError):  # pragma: no cover - corrupted payload
        return {}
