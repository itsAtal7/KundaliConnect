"""Chat lifecycle, privacy gates, unread counters and realtime fan-out."""
import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.common.exceptions import BusinessRuleViolation, NotFound, PermissionDenied

from .models import (
    ChatAttachment,
    ChatWsTicket,
    Conversation,
    ConversationPresence,
    Message,
)

MAX_BODY = 4000
TICKET_TTL_SECONDS = 30
PRESENCE_WINDOW_SECONDS = 90


def can_access(user, conversation: Conversation) -> bool:
    """Only the customer and the assigned astrologer; Super Admin is never a participant."""
    if not getattr(user, "is_authenticated", False):
        return False
    return getattr(user, "id", None) in conversation.participant_ids()


def conversations_for(user):
    return (
        Conversation.objects.filter(
            Q(customer=user) | Q(astrologer__user=user)
        )
        .select_related("customer", "astrologer", "astrologer__user")
        .prefetch_related("messages", "presence")
    )


def get_for_participant(user, conversation_id) -> Conversation:
    conversation = (
        Conversation.objects.select_related("customer", "astrologer", "astrologer__user")
        .prefetch_related("messages", "presence")
        .filter(pk=conversation_id)
        .first()
    )
    if conversation is None or not can_access(user, conversation):
        raise NotFound("Conversation not found.")
    return conversation


def conversation_for_booking(booking) -> Conversation:
    """Create the single thread for a confirmed consultation (FR-CHAT-01)."""
    conversation, created = Conversation.objects.get_or_create(
        customer=booking.customer,
        astrologer=booking.astrologer,
        consultation_booking=booking,
        defaults={
            "subject": f"{booking.service_title_snapshot} · {booking.booking_number}"
        },
    )
    if created:
        Message.objects.create(
            conversation=conversation,
            sender=None,
            message_type=Message.Type.SYSTEM,
            body=(
                "This private thread is open for the consultation. "
                "Only you and your astrologer can read it."
            ),
        )
        conversation.last_message_at = timezone.now()
        conversation.save(update_fields=["last_message_at", "updated_at"])
    return conversation


def direct_conversation(customer, astrologer) -> Conversation:
    """Open (or reuse) the customer's direct thread with one astrologer."""
    conversation = Conversation.objects.filter(
        customer=customer, astrologer=astrologer, consultation_booking__isnull=True
    ).first()
    if conversation is not None:
        return conversation

    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(
                customer=customer,
                astrologer=astrologer,
                consultation_booking=None,
                subject=f"Questions for {astrologer.display_name}",
            )
            Message.objects.create(
                conversation=conversation,
                sender=None,
                message_type=Message.Type.SYSTEM,
                body=(
                    "This private thread is open for questions. "
                    "Only you and your astrologer can read it."
                ),
            )
            conversation.last_message_at = timezone.now()
            conversation.save(update_fields=["last_message_at", "updated_at"])
    except IntegrityError:
        conversation = Conversation.objects.get(
            customer=customer,
            astrologer=astrologer,
            consultation_booking__isnull=True,
        )
    return conversation


def _counter_field(conversation, user) -> str:
    return (
        "customer_unread_count"
        if getattr(user, "id", None) == conversation.customer_id
        else "astrologer_unread_count"
    )


def _recipient(conversation, sender):
    if sender.id == conversation.customer_id:
        return conversation.astrologer.user
    return conversation.customer


def is_online(conversation, user) -> bool:
    cutoff = timezone.now() - timedelta(seconds=PRESENCE_WINDOW_SECONDS)
    return ConversationPresence.objects.filter(
        conversation=conversation, user=user, last_seen_at__gte=cutoff
    ).exists()


def touch_presence(conversation, user) -> None:
    ConversationPresence.objects.update_or_create(
        conversation=conversation,
        user=user,
        defaults={"last_seen_at": timezone.now()},
    )


def clear_presence(conversation, user) -> None:
    ConversationPresence.objects.filter(conversation=conversation, user=user).delete()


def _validate_attachment(conversation, uploader, attachment_id) -> ChatAttachment:
    attachment = ChatAttachment.objects.filter(
        pk=attachment_id, conversation=conversation, uploader=uploader
    ).first()
    if attachment is None:
        raise NotFound("Attachment not found.")
    return attachment


def send_message(
    conversation: Conversation,
    sender,
    *,
    body: str = "",
    attachment_id=None,
    client_id: str = "",
) -> Message:
    """Persist first, then update counters and notify the counterpart."""
    if conversation.is_locked:
        raise BusinessRuleViolation(
            "This conversation is locked.", code="CONVERSATION_LOCKED"
        )
    body = (body or "").strip()
    if len(body) > MAX_BODY:
        raise BusinessRuleViolation(
            f"Messages must be {MAX_BODY} characters or fewer.",
            code="MESSAGE_TOO_LONG",
        )
    attachment = None
    if attachment_id:
        attachment = _validate_attachment(conversation, sender, attachment_id)
    if not body and attachment is None:
        raise BusinessRuleViolation("Write a message or attach a file.", code="EMPTY_MESSAGE")

    with transaction.atomic():
        conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
        message = Message.objects.create(
            conversation=conversation,
            sender=sender,
            body=body,
            attachment=attachment,
            message_type=(
                Message.Type.ATTACHMENT if attachment is not None else Message.Type.TEXT
            ),
            client_id=(client_id or "")[:64],
            delivered_at=timezone.now(),
        )
        counter = _counter_field(conversation, sender)
        conversation.last_message_at = message.created_at
        if counter == "customer_unread_count":
            conversation.astrologer_unread_count += 1
        else:
            conversation.customer_unread_count += 1
        conversation.save(
            update_fields=[
                "last_message_at",
                counter,
                "customer_unread_count",
                "astrologer_unread_count",
                "updated_at",
            ]
        )

    origin = "chat.message"
    recipient = _recipient(conversation, sender)
    from apps.notifications.services import notify

    notify(
        recipient,
        type=origin,
        title="New message",
        body=(body[:120] if body else "You received a file."),
        data={
            "conversation_id": str(conversation.id),
            "message_id": str(message.id),
        },
        email=not is_online(conversation, recipient),
        transactional=False,
    )

    from .realtime import broadcast_message, broadcast_presence

    broadcast_message(conversation, message)
    broadcast_presence(conversation, sender.id, "online")
    return message


def mark_read(conversation: Conversation, user, message_id=None) -> int:
    """Mark the counterpart's messages read and clear the viewer's counter."""
    with transaction.atomic():
        conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
        queryset = conversation.messages.exclude(sender=user).filter(read_at__isnull=True)
        if message_id:
            queryset = queryset.filter(pk=message_id)
        updated = queryset.update(read_at=timezone.now(), delivered_at=timezone.now())
        if getattr(user, "id", None) == conversation.customer_id:
            conversation.customer_unread_count = 0
        else:
            conversation.astrologer_unread_count = 0
        conversation.save(
            update_fields=[
                "customer_unread_count",
                "astrologer_unread_count",
                "updated_at",
            ]
        )

    if message_id:
        from .realtime import broadcast_read

        broadcast_read(conversation, message_id, user.id)
    return updated


def create_ws_ticket(user, conversation: Conversation):
    raw = secrets.token_urlsafe(32)
    ChatWsTicket.objects.create(
        ticket_hash=hashlib.sha256(raw.encode()).hexdigest(),
        user=user,
        conversation=conversation,
        expires_at=timezone.now() + timedelta(seconds=TICKET_TTL_SECONDS),
    )
    return raw, TICKET_TTL_SECONDS


def consume_ws_ticket(raw_ticket: str, conversation_id):
    """Return (user, conversation) once, or None. Never reveals which check failed."""
    if not raw_ticket:
        return None
    digest = hashlib.sha256(raw_ticket.encode()).hexdigest()
    with transaction.atomic():
        ticket = (
            ChatWsTicket.objects.select_for_update()
            .select_related("user", "conversation", "conversation__astrologer")
            .filter(ticket_hash=digest, conversation_id=conversation_id)
            .first()
        )
        if ticket is None or ticket.used_at is not None:
            return None
        if ticket.expires_at < timezone.now():
            return None
        if not ticket.user.is_active:
            return None
        if not can_access(ticket.user, ticket.conversation):
            return None
        ticket.used_at = timezone.now()
        ticket.save(update_fields=["used_at"])
        return ticket.user, ticket.conversation


def attachment_for_download(user, conversation_id, message_id) -> ChatAttachment:
    conversation = get_for_participant(user, conversation_id)
    message = conversation.messages.filter(pk=message_id).first()
    if message is None or message.attachment is None:
        raise NotFound("No attachment on this message.")
    return message.attachment


def store_attachment(conversation, uploader, upload) -> ChatAttachment:
    from django.conf import settings

    if upload.size == 0:
        raise BusinessRuleViolation("The file is empty.", code="VALIDATION_ERROR")
    if upload.size > settings.CHAT_ATTACHMENT_MAX_BYTES:
        raise BusinessRuleViolation(
            f"Files must be {settings.CHAT_ATTACHMENT_MAX_BYTES // (1024 * 1024)} MB "
            "or smaller.",
            code="FILE_TOO_LARGE",
        )
    content_type = (upload.content_type or "").lower()
    if content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/pdf",
    }:
        raise BusinessRuleViolation(
            "Attach a JPG, PNG, WebP or PDF file.", code="UNSUPPORTED_FILE_TYPE"
        )
    attachment = ChatAttachment.objects.create(
        conversation=conversation,
        uploader=uploader,
        file=upload,
        original_name=(upload.name or "")[:255],
        content_type=content_type,
        size_bytes=upload.size,
    )
    return attachment


def lock_conversation(conversation, locked=True) -> Conversation:
    conversation.is_locked = locked
    conversation.save(update_fields=["is_locked", "updated_at"])
    return conversation
