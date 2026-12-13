"""Private customer ↔ astrologer chat (FR-CHAT-01..05, OD-03).

There is no administrative read path: every queryset is filtered by
participant and no admin endpoint exposes messages or attachments.
"""
from django.conf import settings
from django.db import models

from apps.common.models import BaseModel, TimeStampedModel, UUIDModel

from .storage import private_chat_storage


class Conversation(BaseModel):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="conversations",
    )
    astrologer = models.ForeignKey(
        "astrologers.AstrologerProfile",
        on_delete=models.PROTECT,
        related_name="conversations",
    )
    consultation_booking = models.ForeignKey(
        "consultations.ConsultationBooking",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="conversations",
    )
    subject = models.CharField(max_length=200, blank=True, default="")
    last_message_at = models.DateTimeField(null=True, blank=True)
    customer_unread_count = models.PositiveIntegerField(default=0)
    astrologer_unread_count = models.PositiveIntegerField(default=0)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]
        indexes = [
            models.Index(fields=["customer", "-last_message_at"]),
            models.Index(fields=["astrologer", "-last_message_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "astrologer", "consultation_booking"],
                name="one_conversation_per_booking",
            ),
            models.UniqueConstraint(
                fields=["customer", "astrologer"],
                condition=models.Q(consultation_booking__isnull=True),
                name="one_direct_conversation_per_pair",
            ),
        ]

    def __str__(self):
        return f"{self.customer_id} · {self.astrologer_id}"

    def participant_ids(self) -> set:
        return {self.customer_id, self.astrologer.user_id}

    def unread_for(self, user) -> int:
        if getattr(user, "id", None) == self.customer_id:
            return self.customer_unread_count
        if getattr(user, "id", None) == self.astrologer.user_id:
            return self.astrologer_unread_count
        return 0


class ChatAttachment(UUIDModel, TimeStampedModel):
    """Private chat file; the download endpoint checks the participant first."""

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="attachments"
    )
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="chat_attachments",
    )
    file = models.FileField(
        upload_to="chat-attachments/%Y/%m/",
        storage=private_chat_storage,
        max_length=255,
    )
    original_name = models.CharField(max_length=255, blank=True, default="")
    content_type = models.CharField(max_length=100, blank=True, default="")
    size_bytes = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_name or str(self.id)


class Message(UUIDModel, TimeStampedModel):
    class Type(models.TextChoices):
        TEXT = "TEXT", "Text"
        ATTACHMENT = "ATTACHMENT", "Attachment"
        SYSTEM = "SYSTEM", "System"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="chat_messages",
    )
    body = models.TextField(blank=True, default="")
    attachment = models.ForeignKey(
        ChatAttachment,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="messages",
    )
    message_type = models.CharField(
        max_length=12, choices=Type.choices, default=Type.TEXT
    )
    read_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    client_id = models.CharField(max_length=64, blank=True, default="")
    deleted_by_sender = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
            models.Index(fields=["conversation", "read_at"]),
        ]

    def __str__(self):
        return f"{self.conversation_id} · {self.message_type}"


class ChatWsTicket(UUIDModel, TimeStampedModel):
    """Single-use, 30-second ticket so the JWT never travels in a URL."""

    ticket_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="ws_tickets"
    )
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"ticket:{self.id}"


class ConversationPresence(UUIDModel, TimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="presence"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    last_seen_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"], name="one_presence_per_participant"
            ),
        ]
        indexes = [models.Index(fields=["conversation", "last_seen_at"])]
