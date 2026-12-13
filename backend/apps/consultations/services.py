"""Consultation scheduling and booking services.

All slot and money decisions happen server-side inside ``transaction.atomic()``;
the partial unique index on ``consultation_slots`` is the final guard against
double booking (BR-032).
"""
from datetime import datetime, time as time_cls, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.astrologers.models import AstrologerAvailability, AstrologerException
from apps.audit.services import record as audit_record
from apps.common.exceptions import (
    APIError,
    BusinessRuleViolation,
    Conflict,
    NotFound,
)
from apps.common.sequences import next_number

from .models import (
    BookingReschedule,
    ConsultationBooking,
    ConsultationService,
    ConsultationSlot,
    KundaliDetail,
)

MONEY = Decimal("0.01")


def quantize(value) -> Decimal:
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def _zone(profile) -> ZoneInfo:
    try:
        return ZoneInfo(profile.timezone or "Asia/Kolkata")
    except Exception:  # pragma: no cover - invalid stored timezone
        return ZoneInfo("Asia/Kolkata")


def _local(profile, target_date, clock: time_cls) -> datetime:
    return datetime.combine(target_date, clock, tzinfo=_zone(profile))


def _is_blocked(exceptions, local_start: datetime, local_end: datetime) -> bool:
    for exception in exceptions:
        if exception.start_time is None:
            return True
        if local_start.time() < exception.end_time and local_end.time() > exception.start_time:
            return True
    return False


def generate_slots(profile, service, target_date) -> list[dict]:
    """Return bookable slots for one service/date, creating stable slot rows."""
    now = timezone.now()
    min_start = now + timedelta(hours=settings.BOOKING_MIN_NOTICE_HOURS)
    max_start = now + timedelta(days=settings.BOOKING_HORIZON_DAYS)

    rules = AstrologerAvailability.objects.filter(
        astrologer=profile,
        weekday=target_date.weekday(),
        mode=service.mode,
        is_active=True,
    )
    if not rules.exists():
        return []

    exceptions = list(
        AstrologerException.objects.filter(
            astrologer=profile, date=target_date, is_unavailable=True
        )
    )
    if any(exception.start_time is None for exception in exceptions):
        return []

    day_start = _local(profile, target_date, time_cls.min)
    day_end = day_start + timedelta(days=1)
    existing = {
        slot.starts_at: slot
        # Slots belong to one service, so keep the service in the filter.
        # Without it, a slot of another service at the same time is reused, and
        # the booking then fails because its service does not match.
        for slot in ConsultationSlot.objects.filter(
            astrologer=profile,
            service=service,
            starts_at__gte=day_start,
            starts_at__lt=day_end,
        )
    }

    duration = timedelta(minutes=service.duration_minutes)
    slots: list[dict] = []
    seen: set[datetime] = set()

    for rule in rules:
        local_end = _local(profile, target_date, rule.end_time)
        cursor = _local(profile, target_date, rule.start_time)
        while cursor + duration <= local_end:
            local_start, local_finish = cursor, cursor + duration
            cursor += timedelta(minutes=rule.slot_minutes)
            starts_at = local_start.astimezone(dt_timezone.utc)

            if starts_at in seen:
                continue
            seen.add(starts_at)
            if starts_at < min_start or starts_at > max_start:
                continue
            if _is_blocked(exceptions, local_start, local_finish):
                continue

            record = existing.get(starts_at)
            if record is None:
                try:
                    record, _ = ConsultationSlot.objects.get_or_create(
                        astrologer=profile,
                        service=service,
                        starts_at=starts_at,
                        defaults={
                            "ends_at": local_finish.astimezone(dt_timezone.utc),
                            "status": ConsultationSlot.Status.AVAILABLE,
                        },
                    )
                except IntegrityError:
                    record = ConsultationSlot.objects.filter(
                        astrologer=profile, service=service, starts_at=starts_at
                    ).first()
                    if record is None:
                        continue
            elif record.status == ConsultationSlot.Status.BOOKED:
                continue
            elif record.status == ConsultationSlot.Status.BLOCKED:
                continue
            elif (
                record.status == ConsultationSlot.Status.HELD
                and record.held_until
                and record.held_until > now
            ):
                continue
            elif record.status == ConsultationSlot.Status.HELD:
                record.status = ConsultationSlot.Status.AVAILABLE
                record.held_until = None
                record.ends_at = local_finish.astimezone(dt_timezone.utc)
                record.save(update_fields=["status", "held_until", "ends_at", "updated_at"])

            slots.append(
                {
                    "id": str(record.id),
                    "starts_at": record.starts_at.isoformat(),
                    "ends_at": record.ends_at.isoformat(),
                    "label": local_start.strftime("%H:%M"),
                    "date": target_date.isoformat(),
                }
            )

    slots.sort(key=lambda item: item["starts_at"])
    return slots


def create_booking(customer, validated_data) -> tuple[ConsultationBooking, dict]:
    """Hold a slot and create a PENDING_PAYMENT booking with encrypted Kundali data."""
    now = timezone.now()
    service = (
        ConsultationService.objects.select_related("astrologer", "category")
        .filter(
            pk=validated_data["service_id"],
            is_active=True,
            deleted_at__isnull=True,
        )
        .first()
    )
    if service is None:
        raise NotFound("Consultation service not found.")

    profile = service.astrologer
    if not profile.user.is_active or not profile.is_verified:
        raise BusinessRuleViolation(
            "This astrologer is not accepting bookings right now.",
            code="ASTROLOGER_UNAVAILABLE",
        )
    if not profile.is_accepting_bookings:
        raise BusinessRuleViolation(
            "This astrologer has paused new bookings.", code="ASTROLOGER_UNAVAILABLE"
        )

    birth = validated_data["birth_details"]
    contact = validated_data["contact"]

    try:
        with transaction.atomic():
            slot = (
                ConsultationSlot.objects.select_for_update()
                .filter(pk=validated_data["slot_id"], service=service)
                .first()
            )
            if slot is None:
                raise NotFound("This slot is no longer available.")
            if slot.status == ConsultationSlot.Status.BOOKED:
                raise Conflict(
                    "That slot has just been booked. Please choose another.",
                    code="BOOKING_SLOT_UNAVAILABLE",
                )
            if (
                slot.status == ConsultationSlot.Status.HELD
                and slot.held_until
                and slot.held_until > now
            ):
                raise Conflict(
                    "That slot is on hold for another customer. Please choose another.",
                    code="BOOKING_SLOT_UNAVAILABLE",
                )
            if slot.starts_at < now + timedelta(
                hours=settings.BOOKING_MIN_NOTICE_HOURS
            ):
                raise BusinessRuleViolation(
                    "Please choose a slot at least "
                    f"{settings.BOOKING_MIN_NOTICE_HOURS} hours ahead.",
                    code="SLOT_TOO_SOON",
                )
            if slot.starts_at > now + timedelta(days=settings.BOOKING_HORIZON_DAYS):
                raise BusinessRuleViolation(
                    "Bookings open up to "
                    f"{settings.BOOKING_HORIZON_DAYS} days ahead.",
                    code="SLOT_TOO_FAR",
                )

            slot.status = ConsultationSlot.Status.HELD
            slot.held_until = now + timedelta(minutes=settings.BOOKING_HOLD_MINUTES)
            slot.save(update_fields=["status", "held_until", "updated_at"])

            from apps.payments.services import resolve_platform_fee

            price = quantize(service.price)
            fee, rule_snapshot = resolve_platform_fee(
                price, astrologer=profile, category=service.category
            )

            booking = ConsultationBooking.objects.create(
                booking_number=next_number("consultation_booking", "CONS"),
                customer=customer,
                astrologer=profile,
                service=service,
                category_name_snapshot=service.category.name,
                service_title_snapshot=service.title,
                mode=service.mode,
                starts_at=slot.starts_at,
                ends_at=slot.ends_at,
                timezone=profile.timezone,
                astrologer_price_snapshot=price,
                platform_fee_snapshot=fee,
                total_amount=price + fee,
                status=ConsultationBooking.Status.PENDING_PAYMENT,
                contact_name=contact["name"],
                contact_email=contact["email"],
                contact_whatsapp=contact["whatsapp"],
                preparation_instructions_snapshot=service.preparation_instructions,
                hold_expires_at=slot.held_until,
            )
            slot.booking = booking
            slot.save(update_fields=["booking", "updated_at"])

            KundaliDetail.objects.create(
                booking=booking,
                full_name_encrypted=KundaliDetail.encrypt_value(birth["full_name"]),
                birth_place_encrypted=KundaliDetail.encrypt_value(birth["birth_place"]),
                current_location_encrypted=KundaliDetail.encrypt_value(
                    birth.get("current_location") or ""
                ),
                questions_encrypted=KundaliDetail.encrypt_value(
                    validated_data.get("questions") or ""
                ),
                date_of_birth=birth["date_of_birth"],
                time_of_birth=birth.get("time_of_birth"),
                birth_time_unknown=birth.get("birth_time_unknown", False),
                gender=birth.get("gender") or "",
                extra_answers=birth.get("extra_answers") or {},
            )

            from apps.payments.services import create_intent_for_booking

            payment_intent = create_intent_for_booking(booking)
    except IntegrityError as exc:
        raise Conflict(
            "That slot has just been taken. Please choose another.",
            code="BOOKING_SLOT_UNAVAILABLE",
        ) from exc

    audit_record(
        actor=customer,
        action="booking.create",
        entity_type="consultation_booking",
        entity_id=str(booking.id),
        after={
            "booking_number": booking.booking_number,
            "status": booking.status,
            "total_amount": str(booking.total_amount),
            "fee_rule": rule_snapshot,
        },
    )
    return booking, payment_intent


def confirm_booking(booking) -> ConsultationBooking:
    """Idempotently confirm a paid booking and open the commission ledger row."""
    from apps.notifications.services import notify, notify_admins

    with transaction.atomic():
        booking = ConsultationBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == ConsultationBooking.Status.CONFIRMED:
            return booking
        if booking.status != ConsultationBooking.Status.PENDING_PAYMENT:
            raise BusinessRuleViolation(
                "This booking can no longer be confirmed.",
                code="PAYMENT_ALREADY_COMPLETED",
            )

        slot = (
            ConsultationSlot.objects.select_for_update()
            .filter(booking=booking)
            .first()
        )
        if slot is not None:
            slot.status = ConsultationSlot.Status.BOOKED
            slot.held_until = None
            slot.save(update_fields=["status", "held_until", "updated_at"])

        booking.status = ConsultationBooking.Status.CONFIRMED
        booking.hold_expires_at = None
        booking.save(update_fields=["status", "hold_expires_at", "updated_at"])

        from apps.payments.models import Commission

        Commission.objects.get_or_create(
            source_type=Commission.Source.CONSULTATION,
            consultation_booking=booking,
            defaults={
                "astrologer": booking.astrologer,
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

        # One private thread per confirmed booking (FR-CHAT-01).
        from apps.chat.services import conversation_for_booking

        conversation_for_booking(booking)

    audit_record(
        actor=None,
        action="booking.status_change",
        entity_type="consultation_booking",
        entity_id=str(booking.id),
        after={"status": booking.status, "booking_number": booking.booking_number},
    )

    notify(
        booking.customer,
        type="booking.confirmed",
        title="Consultation confirmed",
        body=(
            f"Your {booking.service_title_snapshot} consultation is confirmed for "
            f"{timezone.localtime(booking.starts_at).strftime('%d %b %Y, %H:%M')} UTC."
        ),
        data={"booking_id": str(booking.id), "booking_number": booking.booking_number},
    )
    notify(
        booking.astrologer.user,
        type="booking.new",
        title="New consultation booked",
        body=(
            f"{booking.contact_name} booked {booking.service_title_snapshot}. "
            f"Booking {booking.booking_number}."
        ),
        data={"booking_id": str(booking.id)},
    )
    notify_admins(
        type="booking.new",
        title="New paid consultation",
        body=f"{booking.booking_number} · {booking.total_amount} INR",
        data={"booking_id": str(booking.id)},
    )
    return booking


def _release_slots(booking) -> None:
    for slot in ConsultationSlot.objects.select_for_update().filter(booking=booking):
        if slot.status in {
            ConsultationSlot.Status.HELD,
            ConsultationSlot.Status.BOOKED,
        }:
            slot.status = ConsultationSlot.Status.AVAILABLE
            slot.booking = None
            slot.held_until = None
            slot.save(
                update_fields=["status", "booking", "held_until", "updated_at"]
            )


def cancel_booking(
    booking, *, actor, reason: str = "", enforce_window: bool = True
) -> ConsultationBooking:
    now = timezone.now()
    with transaction.atomic():
        booking = ConsultationBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status in {
            ConsultationBooking.Status.CANCELLED,
            ConsultationBooking.Status.REFUNDED,
        }:
            return booking
        if (
            enforce_window
            and actor is not None
            and actor.id == booking.customer_id
            and booking.starts_at - now
            < timedelta(hours=settings.CONSULTATION_CANCEL_HOURS)
        ):
            raise BusinessRuleViolation(
                "Cancellations are closed inside "
                f"{settings.CONSULTATION_CANCEL_HOURS} hours of the consultation. "
                "Please contact support.",
                code="CANCEL_WINDOW_CLOSED",
            )
        _release_slots(booking)
        booking.status = ConsultationBooking.Status.CANCELLED
        booking.cancel_reason = reason
        booking.cancelled_by = actor
        booking.cancelled_at = now
        booking.save(
            update_fields=[
                "status",
                "cancel_reason",
                "cancelled_by",
                "cancelled_at",
                "updated_at",
            ]
        )

    audit_record(
        actor=actor,
        action="booking.cancel",
        entity_type="consultation_booking",
        entity_id=str(booking.id),
        before={"status": ConsultationBooking.Status.CONFIRMED},
        after={"status": booking.status, "reason": reason},
    )
    return booking


def reschedule_booking(
    booking, *, new_slot_id, actor, reason: str = ""
) -> ConsultationBooking:
    """Move a confirmed booking to another open slot (BR-037)."""
    from apps.notifications.services import notify

    now = timezone.now()
    try:
        with transaction.atomic():
            booking = ConsultationBooking.objects.select_for_update().get(pk=booking.pk)
            if booking.status not in {
                ConsultationBooking.Status.CONFIRMED,
                ConsultationBooking.Status.RESCHEDULED,
            }:
                raise BusinessRuleViolation(
                    "Only a confirmed consultation can be rescheduled.",
                    code="INVALID_TRANSITION",
                )
            if booking.reschedule_count >= settings.MAX_RESCHEDULES:
                raise BusinessRuleViolation(
                    f"A booking can be rescheduled at most {settings.MAX_RESCHEDULES} times.",
                    code="RESCHEDULE_LIMIT_REACHED",
                )
            if (
                actor is not None
                and actor.id == booking.customer_id
                and booking.starts_at - now
                < timedelta(hours=settings.CONSULTATION_RESCHEDULE_HOURS)
            ):
                raise BusinessRuleViolation(
                    "Rescheduling closes "
                    f"{settings.CONSULTATION_RESCHEDULE_HOURS} hours before the consultation.",
                    code="RESCHEDULE_WINDOW_CLOSED",
                )

            new_slot = (
                ConsultationSlot.objects.select_for_update()
                .filter(pk=new_slot_id, service=booking.service)
                .first()
            )
            if new_slot is None:
                raise NotFound("That slot is not available for this consultation.")
            if new_slot.starts_at < now + timedelta(
                hours=settings.BOOKING_MIN_NOTICE_HOURS
            ):
                raise BusinessRuleViolation(
                    "Please choose a slot at least "
                    f"{settings.BOOKING_MIN_NOTICE_HOURS} hours ahead.",
                    code="SLOT_TOO_SOON",
                )
            if new_slot.starts_at > now + timedelta(
                days=settings.BOOKING_HORIZON_DAYS
            ):
                raise BusinessRuleViolation(
                    "Bookings open up to "
                    f"{settings.BOOKING_HORIZON_DAYS} days ahead.",
                    code="SLOT_TOO_FAR",
                )

            current_slot = (
                ConsultationSlot.objects.select_for_update()
                .filter(booking=booking)
                .first()
            )
            if current_slot is not None and current_slot.pk == new_slot.pk:
                raise APIError(
                    "This is already your booked time.", code="VALIDATION_ERROR"
                )
            if new_slot.status == ConsultationSlot.Status.BOOKED:
                raise Conflict(
                    "That slot has just been booked. Please choose another.",
                    code="BOOKING_SLOT_UNAVAILABLE",
                )
            if (
                new_slot.status == ConsultationSlot.Status.HELD
                and new_slot.held_until
                and new_slot.held_until > now
            ):
                raise Conflict(
                    "That slot is on hold for another customer. Please choose another.",
                    code="BOOKING_SLOT_UNAVAILABLE",
                )

            previous_start = booking.starts_at
            if current_slot is not None:
                current_slot.status = ConsultationSlot.Status.AVAILABLE
                current_slot.booking = None
                current_slot.held_until = None
                current_slot.save(
                    update_fields=["status", "booking", "held_until", "updated_at"]
                )

            new_slot.status = ConsultationSlot.Status.BOOKED
            new_slot.booking = booking
            new_slot.held_until = None
            new_slot.save(
                update_fields=["status", "booking", "held_until", "updated_at"]
            )

            booking.starts_at = new_slot.starts_at
            booking.ends_at = new_slot.ends_at
            booking.timezone = booking.astrologer.timezone
            booking.status = ConsultationBooking.Status.RESCHEDULED
            booking.reschedule_count += 1
            booking.save(
                update_fields=[
                    "starts_at",
                    "ends_at",
                    "timezone",
                    "status",
                    "reschedule_count",
                    "updated_at",
                ]
            )

            BookingReschedule.objects.create(
                booking=booking,
                from_start=previous_start,
                to_start=new_slot.starts_at,
                requested_by=actor,
                reason=reason,
            )
            # BR-037: the booking passes through RESCHEDULED and is confirmed
            # again on the new slot in the same transaction.
            booking = transition_booking(
                booking, ConsultationBooking.Status.CONFIRMED, actor
            )
    except IntegrityError as exc:
        raise Conflict(
            "That slot has just been taken. Please choose another.",
            code="BOOKING_SLOT_UNAVAILABLE",
        ) from exc

    audit_record(
        actor=actor,
        action="booking.reschedule",
        entity_type="consultation_booking",
        entity_id=str(booking.id),
        before={"starts_at": previous_start.isoformat()},
        after={
            "starts_at": booking.starts_at.isoformat(),
            "reschedule_count": booking.reschedule_count,
            "reason": reason,
        },
    )

    try:
        local_time = booking.starts_at.astimezone(
            ZoneInfo(booking.timezone or "Asia/Kolkata")
        ).strftime("%d %b %Y, %H:%M")
    except Exception:  # pragma: no cover - bad stored timezone
        local_time = booking.starts_at.isoformat()
    notify(
        booking.customer,
        type="booking.rescheduled",
        title="Consultation rescheduled",
        body=(
            f"Your consultation {booking.booking_number} now starts on "
            f"{local_time} IST."
        ),
        data={"booking_id": str(booking.id)},
    )
    notify(
        booking.astrologer.user,
        type="booking.rescheduled",
        title="Consultation rescheduled",
        body=(
            f"{booking.contact_name} moved {booking.booking_number} to "
            f"{local_time} IST."
        ),
        data={"booking_id": str(booking.id)},
    )
    return booking


ALLOWED_TRANSITIONS = {
    ConsultationBooking.Status.PENDING_PAYMENT: {
        ConsultationBooking.Status.CANCELLED,
    },
    ConsultationBooking.Status.CONFIRMED: {
        ConsultationBooking.Status.IN_PROGRESS,
        ConsultationBooking.Status.COMPLETED,
        ConsultationBooking.Status.NO_SHOW,
        ConsultationBooking.Status.CANCELLED,
    },
    ConsultationBooking.Status.RESCHEDULED: {
        ConsultationBooking.Status.CONFIRMED,
        ConsultationBooking.Status.CANCELLED,
    },
    ConsultationBooking.Status.IN_PROGRESS: {
        ConsultationBooking.Status.COMPLETED,
        ConsultationBooking.Status.NO_SHOW,
    },
}


def transition_booking(booking, new_status: str, actor) -> ConsultationBooking:
    with transaction.atomic():
        booking = ConsultationBooking.objects.select_for_update().get(pk=booking.pk)
        allowed = ALLOWED_TRANSITIONS.get(booking.status, set())
        if new_status not in allowed:
            raise BusinessRuleViolation(
                f"A {booking.status} booking cannot move to {new_status}.",
                code="INVALID_TRANSITION",
            )
        previous = booking.status
        if new_status == ConsultationBooking.Status.CANCELLED:
            _release_slots(booking)
            booking.cancelled_by = actor
            booking.cancelled_at = timezone.now()
        booking.status = new_status
        if new_status == ConsultationBooking.Status.COMPLETED:
            booking.completed_at = timezone.now()
        booking.save(
            update_fields=[
                "status",
                "completed_at",
                "cancelled_by",
                "cancelled_at",
                "updated_at",
            ]
        )

    audit_record(
        actor=actor,
        action="booking.status_change",
        entity_type="consultation_booking",
        entity_id=str(booking.id),
        before={"status": previous},
        after={"status": new_status},
    )
    return booking


def expire_pending_holds() -> int:
    """Cancel unpaid bookings whose hold window has passed (BR-030)."""
    expired = ConsultationBooking.objects.filter(
        status=ConsultationBooking.Status.PENDING_PAYMENT,
        hold_expires_at__lt=timezone.now(),
    )
    count = 0
    for booking in expired:
        cancel_booking(
            booking,
            actor=None,
            reason="Payment hold expired",
            enforce_window=False,
        )
        count += 1
    return count
