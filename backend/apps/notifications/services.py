"""Notification fan-out.

Phase 2 ships in-app + email synchronously. WhatsApp stays behind the adapter
flag until templates are approved (BR-116); Celery routing arrives in Phase 5.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Notification, NotificationDelivery

logger = logging.getLogger(__name__)


def _preferences(user):
    from .models import NotificationPreference

    return NotificationPreference.objects.filter(user=user).first()


def notify(user, *, type: str, title: str, body: str = "", data: dict | None = None,
           email: bool = True, whatsapp: bool = True,
           transactional: bool = True) -> Notification:
    """Persist in-app first, then try email/WhatsApp without blocking the caller.

    ``transactional`` notifications (auth, payments, orders, bookings) always go
    out. Optional ones (chat, product updates) follow the user's preferences.
    """
    notification = Notification.objects.create(
        user=user,
        type=type,
        title=title,
        body=body,
        data=data or {},
        channels_sent=["IN_APP"],
    )
    NotificationDelivery.objects.create(
        notification=notification,
        channel=NotificationDelivery.Channel.IN_APP,
        status=NotificationDelivery.Status.SENT,
        sent_at=timezone.now(),
    )

    preferences = _preferences(user)
    email_allowed = email and (
        transactional or getattr(preferences, "email_enabled", True)
    )
    whatsapp_allowed = whatsapp and (
        transactional or getattr(preferences, "whatsapp_enabled", True)
    )

    if email_allowed and user.email:
        try:
            send_mail(
                title,
                body or title,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )
        except Exception as exc:  # pragma: no cover - backend dependent
            logger.warning("Notification email failed for %s: %s", user.id, exc)
            NotificationDelivery.objects.create(
                notification=notification,
                channel=NotificationDelivery.Channel.EMAIL,
                status=NotificationDelivery.Status.FAILED,
                attempts=1,
                error=str(exc)[:500],
            )
        else:
            notification.channels_sent = ["IN_APP", "EMAIL"]
            notification.save(update_fields=["channels_sent", "updated_at"])
            NotificationDelivery.objects.create(
                notification=notification,
                channel=NotificationDelivery.Channel.EMAIL,
                status=NotificationDelivery.Status.SENT,
                attempts=1,
                sent_at=timezone.now(),
            )
    else:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=NotificationDelivery.Channel.EMAIL,
            status=NotificationDelivery.Status.SKIPPED,
        )

    _deliver_whatsapp(notification, user, whatsapp_allowed)
    return notification


def _deliver_whatsapp(notification, user, allowed: bool) -> None:
    from . import whatsapp
    from .models import NotificationDelivery

    phone = getattr(user, "phone", None)
    if not allowed or not phone:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=NotificationDelivery.Channel.WHATSAPP,
            status=NotificationDelivery.Status.SKIPPED,
        )
        return
    if not whatsapp.is_configured():
        NotificationDelivery.objects.create(
            notification=notification,
            channel=NotificationDelivery.Channel.WHATSAPP,
            status=NotificationDelivery.Status.SKIPPED,
            error="WhatsApp provider is not configured.",
        )
        return
    try:
        provider_id = whatsapp.send_text(phone, notification.body or notification.title)
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("WhatsApp send failed for %s: %s", user.id, exc)
        NotificationDelivery.objects.create(
            notification=notification,
            channel=NotificationDelivery.Channel.WHATSAPP,
            status=NotificationDelivery.Status.FAILED,
            attempts=1,
            error=str(exc)[:500],
        )
    else:
        NotificationDelivery.objects.create(
            notification=notification,
            channel=NotificationDelivery.Channel.WHATSAPP,
            status=NotificationDelivery.Status.SENT,
            provider_id=provider_id[:100],
            attempts=1,
            sent_at=timezone.now(),
        )


def notify_admins(**kwargs) -> int:
    from apps.accounts.models import User

    admins = User.objects.filter(role=User.Role.SUPER_ADMIN, is_active=True)
    count = 0
    for admin in admins:
        notify(admin, **kwargs)
        count += 1
    return count


def notify_astrologers(**kwargs) -> int:
    """Notify every active astrologer (shared pooja marketplace)."""
    from apps.accounts.models import User

    astrologers = User.objects.filter(
        role=User.Role.ASTROLOGER, is_active=True
    ).distinct()
    count = 0
    for astrologer in astrologers:
        notify(astrologer, **kwargs)
        count += 1
    return count
