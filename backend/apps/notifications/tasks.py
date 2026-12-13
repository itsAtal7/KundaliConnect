"""Celery retry delivery for failed notifications (FR-NOTI-05).

The request path still delivers synchronously: a slow mail server must never
block a booking, an order or a chat message. Delivery rows that fail are swept
by a periodic Celery task, which retries each channel with a capped attempt
count and exponential back-off.
"""
import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import NotificationDelivery

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


def _backoff_seconds(attempts: int) -> int:
    return min(60 * (2 ** max(attempts - 1, 0)), 3600)


def _fail(delivery: NotificationDelivery, exc: Exception) -> None:
    delivery.status = NotificationDelivery.Status.FAILED
    delivery.attempts += 1
    delivery.error = str(exc)[:500]
    delivery.save(update_fields=["status", "attempts", "error"])


def _sent(delivery: NotificationDelivery, *, provider_id: str = "") -> None:
    delivery.status = NotificationDelivery.Status.SENT
    delivery.attempts += 1
    delivery.error = ""
    delivery.provider_id = provider_id[:100]
    delivery.sent_at = timezone.now()
    delivery.save(
        update_fields=["status", "attempts", "error", "provider_id", "sent_at"]
    )
    notification = delivery.notification
    if delivery.channel not in notification.channels_sent:
        notification.channels_sent = [
            *notification.channels_sent,
            delivery.channel,
        ]
        notification.save(update_fields=["channels_sent", "updated_at"])


def _skip(delivery: NotificationDelivery, reason: str = "") -> None:
    delivery.status = NotificationDelivery.Status.SKIPPED
    delivery.error = reason[:500]
    delivery.save(update_fields=["status", "error"])


def _is_eager(task) -> bool:
    request = getattr(task, "request", None)
    return bool(
        getattr(request, "is_eager", True) or getattr(request, "called_directly", True)
    )


@shared_task(bind=True, name="notifications.deliver", max_retries=MAX_ATTEMPTS)
def deliver_notification_task(self, delivery_id: str) -> str:
    """Send one email/WhatsApp delivery row and record the outcome."""
    delivery = (
        NotificationDelivery.objects.select_related("notification__user")
        .filter(pk=delivery_id)
        .first()
    )
    if delivery is None or delivery.status == NotificationDelivery.Status.SENT:
        return "skipped"
    notification = delivery.notification
    user = notification.user
    try:
        if delivery.channel == NotificationDelivery.Channel.EMAIL:
            if not user.email:
                _skip(delivery, "The account has no email address.")
                return "skipped"
            send_mail(
                notification.title,
                notification.body or notification.title,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )
            _sent(delivery)
        elif delivery.channel == NotificationDelivery.Channel.WHATSAPP:
            from . import whatsapp

            if not getattr(user, "phone", None):
                _skip(delivery, "The account has no phone number.")
                return "skipped"
            if not whatsapp.is_configured():
                _skip(delivery, "WhatsApp provider is not configured.")
                return "skipped"
            provider_id = whatsapp.send_text(
                user.phone, notification.body or notification.title
            )
            _sent(delivery, provider_id=provider_id or "")
        else:
            return "skipped"
    except Exception as exc:
        _fail(delivery, exc)
        logger.warning(
            "Notification delivery %s failed (attempt %s): %s",
            delivery.id,
            delivery.attempts,
            exc,
        )
        if not _is_eager(self) and self.request.retries < MAX_ATTEMPTS:
            raise self.retry(exc=exc, countdown=_backoff_seconds(delivery.attempts))
        return "failed"
    return "sent"


@shared_task(name="notifications.retry_failed")
def retry_failed_notifications_task(limit: int = 50) -> int:
    """Queue every FAILED email/WhatsApp row that still has attempts left."""
    delivery_ids = list(
        NotificationDelivery.objects.filter(
            status=NotificationDelivery.Status.FAILED,
            attempts__lt=MAX_ATTEMPTS,
        )
        .exclude(channel=NotificationDelivery.Channel.IN_APP)
        .order_by("created_at")
        .values_list("id", flat=True)[:limit]
    )
    for delivery_id in delivery_ids:
        deliver_notification_task.delay(str(delivery_id))
    return len(delivery_ids)
