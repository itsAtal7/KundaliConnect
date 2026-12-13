"""Celery retry delivery tests for notifications (FR-NOTI-05)."""
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User

from .models import Notification, NotificationDelivery
from .tasks import (
    MAX_ATTEMPTS,
    deliver_notification_task,
    retry_failed_notifications_task,
)

PASSWORD = "Saffron!2345"


def make_user(email="asha@example.com", phone="+919876543210"):
    user = User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name="Asha Verma",
        is_email_verified=True,
    )
    user.phone = phone
    user.save(update_fields=["phone"])
    return user


def make_delivery(user, channel, status, attempts):
    notification = Notification.objects.create(
        user=user, type="order.confirmed", title="Order confirmed", body="UJ-1"
    )
    return NotificationDelivery.objects.create(
        notification=notification,
        channel=channel,
        status=status,
        attempts=attempts,
        error="smtp timeout" if status == NotificationDelivery.Status.FAILED else "",
    )


class UnreadCountTests(TestCase):
    """Chat messages have their own badge, so they stay out of the bell count."""

    def setUp(self):
        self.user = make_user()
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_chat_notifications_do_not_add_to_the_bell_count(self):
        Notification.objects.create(
            user=self.user, type="chat.message", title="New message", body="Hello"
        )
        Notification.objects.create(
            user=self.user, type="order.confirmed", title="Order confirmed"
        )
        response = self.client.get("/api/v1/notifications/unread-count/")
        assert response.status_code == 200
        assert response.json()["data"]["unread"] == 1


class RetryDeliveryTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_failed_email_is_retried_and_marked_sent(self):
        delivery = make_delivery(
            self.user,
            NotificationDelivery.Channel.EMAIL,
            NotificationDelivery.Status.FAILED,
            1,
        )
        queued = retry_failed_notifications_task()
        assert queued == 1

        delivery.refresh_from_db()
        assert delivery.status == NotificationDelivery.Status.SENT
        assert delivery.attempts == 2
        assert delivery.sent_at is not None
        assert delivery.error == ""
        assert "EMAIL" in delivery.notification.channels_sent

    def test_attempt_cap_stops_the_retry_sweep(self):
        delivery = make_delivery(
            self.user,
            NotificationDelivery.Channel.EMAIL,
            NotificationDelivery.Status.FAILED,
            MAX_ATTEMPTS,
        )
        assert retry_failed_notifications_task() == 0
        delivery.refresh_from_db()
        assert delivery.status == NotificationDelivery.Status.FAILED
        assert delivery.attempts == MAX_ATTEMPTS

    def test_transport_error_keeps_the_row_failed_for_the_next_sweep(self):
        delivery = make_delivery(
            self.user,
            NotificationDelivery.Channel.EMAIL,
            NotificationDelivery.Status.QUEUED,
            0,
        )
        with patch(
            "apps.notifications.tasks.send_mail",
            side_effect=RuntimeError("smtp refused"),
        ):
            result = deliver_notification_task(str(delivery.id))
        assert result == "failed"
        delivery.refresh_from_db()
        assert delivery.status == NotificationDelivery.Status.FAILED
        assert delivery.attempts == 1
        assert "smtp refused" in delivery.error

    def test_whatsapp_is_skipped_cleanly_when_unconfigured(self):
        delivery = make_delivery(
            self.user,
            NotificationDelivery.Channel.WHATSAPP,
            NotificationDelivery.Status.FAILED,
            1,
        )
        assert retry_failed_notifications_task() == 1
        delivery.refresh_from_db()
        assert delivery.status == NotificationDelivery.Status.SKIPPED
        assert "not configured" in delivery.error
