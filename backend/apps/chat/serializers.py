from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.astrologers.models import AstrologerProfile

from .models import ChatAttachment, Conversation, Message
from .services import MAX_BODY, PRESENCE_WINDOW_SECONDS


class ChatUserSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    full_name = serializers.CharField(read_only=True)


class AstrologerSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    display_name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)
    photo_url = serializers.CharField(read_only=True)


class ChatAttachmentSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = ChatAttachment
        fields = (
            "id",
            "original_name",
            "content_type",
            "size_bytes",
            "download_url",
            "created_at",
        )
        read_only_fields = fields

    def get_download_url(self, obj):
        message = obj.messages.first()
        if message is None:
            return None
        return (
            f"/api/v1/conversations/{obj.conversation_id}/messages/{message.id}/attachment/"
        )


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    attachment = ChatAttachmentSerializer(read_only=True)
    is_mine = serializers.SerializerMethodField()
    conversation_id = serializers.UUIDField(read_only=True)
    sender_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "conversation_id",
            "sender_id",
            "sender_name",
            "body",
            "message_type",
            "attachment",
            "read_at",
            "delivered_at",
            "created_at",
            "client_id",
            "is_mine",
        )
        read_only_fields = fields

    def get_sender_name(self, obj):
        if obj.sender is None:
            return "Ujjain"
        return obj.sender.full_name

    def get_is_mine(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return bool(obj.sender_id and user and obj.sender_id == user.id)


class ConversationSerializer(serializers.ModelSerializer):
    customer = ChatUserSerializer(read_only=True)
    astrologer = AstrologerSummarySerializer(read_only=True)
    unread_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    counterpart_is_online = serializers.SerializerMethodField()
    counterpart_last_seen_at = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "subject",
            "customer",
            "astrologer",
            "consultation_booking_id",
            "last_message_at",
            "unread_count",
            "last_message",
            "counterpart_is_online",
            "counterpart_last_seen_at",
            "is_locked",
            "created_at",
        )
        read_only_fields = fields

    def get_unread_count(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return obj.unread_for(user) if user else 0

    def _counterpart(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        if getattr(user, "id", None) == obj.customer_id:
            return obj.astrologer.user
        return obj.customer

    def _presence_row(self, obj, counterpart):
        # presence is prefetched, so this never queries per conversation.
        for row in obj.presence.all():
            if row.user_id == counterpart.id:
                return row
        return None

    def get_counterpart_is_online(self, obj):
        counterpart = self._counterpart(obj)
        if counterpart is None:
            return False
        row = self._presence_row(obj, counterpart)
        if row is None:
            return False
        cutoff = timezone.now() - timedelta(seconds=PRESENCE_WINDOW_SECONDS)
        return row.last_seen_at >= cutoff

    def get_counterpart_last_seen_at(self, obj):
        counterpart = self._counterpart(obj)
        if counterpart is None:
            return None
        row = self._presence_row(obj, counterpart)
        return row.last_seen_at if row else None

    def get_last_message(self, obj):
        messages = list(obj.messages.all())
        if not messages:
            return None
        message = max(messages, key=lambda item: item.created_at)
        return {
            "id": str(message.id),
            "body": (message.body or "")[:140],
            "message_type": message.message_type,
            "sender_id": str(message.sender_id) if message.sender_id else None,
            "created_at": message.created_at,
        }


class MessageCreateSerializer(serializers.Serializer):
    # The service enforces MAX_BODY so the API returns the documented 422 code.
    body = serializers.CharField(
        required=False, allow_blank=True, max_length=10000
    )
    attachment_id = serializers.UUIDField(required=False, allow_null=True)
    client_id = serializers.CharField(
        required=False, allow_blank=True, max_length=64
    )

    def validate(self, attrs):
        if not (attrs.get("body") or "").strip() and not attrs.get("attachment_id"):
            raise serializers.ValidationError(
                {"body": ["Write a message or attach a file."]}
            )
        return attrs


class StartConversationSerializer(serializers.Serializer):
    astrologer = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=AstrologerProfile.objects.filter(
            verification_status=AstrologerProfile.Verification.VERIFIED,
            user__is_active=True,
        ),
    )


class ReadSerializer(serializers.Serializer):
    message_id = serializers.UUIDField(required=False)


class WsTicketRequestSerializer(serializers.Serializer):
    conversation_id = serializers.UUIDField()
