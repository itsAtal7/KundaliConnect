import mimetypes
import os

from django.http import FileResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFound, PermissionDenied

from .models import Message
from .serializers import (
    ChatAttachmentSerializer,
    ConversationSerializer,
    MessageCreateSerializer,
    MessageSerializer,
    ReadSerializer,
    StartConversationSerializer,
    WsTicketRequestSerializer,
)
from .services import (
    attachment_for_download,
    conversations_for,
    create_ws_ticket,
    direct_conversation,
    get_for_participant,
    mark_read,
    send_message,
    store_attachment,
)

MESSAGE_PAGE = 50


class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    """Participant-scoped only. Super Admin receives an empty list and 404s."""

    permission_classes = [IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return conversations_for(self.request.user)

    @action(detail=False, methods=["post"], url_path="start")
    def start(self, request):
        """Let a customer open a direct thread with any listed astrologer."""
        if getattr(request.user, "role", None) != "CUSTOMER":
            raise PermissionDenied(
                "Only customers can start a conversation with an astrologer."
            )
        serializer = StartConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = direct_conversation(
            request.user, serializer.validated_data["astrologer"]
        )
        return Response(
            {
                "success": True,
                "message": "Conversation ready.",
                "data": ConversationSerializer(
                    conversation, context={"request": request}
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get", "post"], url_path="messages")
    def messages(self, request, pk=None):
        conversation = get_for_participant(request.user, pk)

        if request.method == "POST":
            serializer = MessageCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            message = send_message(
                conversation,
                request.user,
                body=serializer.validated_data.get("body", ""),
                attachment_id=serializer.validated_data.get("attachment_id"),
                client_id=serializer.validated_data.get("client_id", ""),
            )
            return Response(
                {
                    "success": True,
                    "message": "Message sent.",
                    "data": MessageSerializer(
                        message, context={"request": request}
                    ).data,
                },
                status=status.HTTP_201_CREATED,
            )

        queryset = conversation.messages.select_related(
            "sender", "attachment"
        ).order_by("created_at")
        before = request.query_params.get("before")
        after = request.query_params.get("after")
        if before:
            queryset = queryset.filter(created_at__lt=before)
        if after:
            queryset = queryset.filter(created_at__gt=after)
        try:
            limit = min(int(request.query_params.get("limit", MESSAGE_PAGE)), 100)
        except (TypeError, ValueError):
            limit = MESSAGE_PAGE
        rows = list(queryset.order_by("-created_at")[:limit])
        rows.reverse()
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": MessageSerializer(
                    rows, many=True, context={"request": request}
                ).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="read")
    def read(self, request, pk=None):
        conversation = get_for_participant(request.user, pk)
        serializer = ReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = mark_read(
            conversation,
            request.user,
            message_id=serializer.validated_data.get("message_id"),
        )
        return Response(
            {
                "success": True,
                "message": "Messages marked read.",
                "data": {"updated": updated},
            }
        )

    @action(detail=True, methods=["post"], url_path="attachments")
    def attachments(self, request, pk=None):
        conversation = get_for_participant(request.user, pk)
        upload = request.FILES.get("file")
        if upload is None:
            raise NotFound("Provide a file.")
        if conversation.is_locked:
            return Response(
                {
                    "success": False,
                    "message": "This conversation is locked.",
                    "code": "CONVERSATION_LOCKED",
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        attachment = store_attachment(conversation, request.user, upload)
        return Response(
            {
                "success": True,
                "message": "Attachment uploaded.",
                "data": ChatAttachmentSerializer(attachment).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AttachmentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id, message_id):
        attachment = attachment_for_download(
            request.user, conversation_id, message_id
        )
        try:
            handle = attachment.file.open("rb")
        except FileNotFoundError:
            raise NotFound("This file is no longer available.")
        filename = attachment.original_name or os.path.basename(attachment.file.name)
        content_type = (
            attachment.content_type
            or mimetypes.guess_type(filename)[0]
            or "application/octet-stream"
        )
        response = FileResponse(
            handle, as_attachment=True, filename=filename, content_type=content_type
        )
        response["Cache-Control"] = "private, no-store"
        return response


class WsTicketView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = WsTicketRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = get_for_participant(
            request.user, serializer.validated_data["conversation_id"]
        )
        if conversation.is_locked:
            return Response(
                {
                    "success": False,
                    "message": "This conversation is locked.",
                    "code": "CONVERSATION_LOCKED",
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        ticket, ttl = create_ws_ticket(request.user, conversation)
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "ticket": ticket,
                    "expires_in": ttl,
                    "ws_url": f"/ws/chat/{conversation.id}/?ticket={ticket}",
                },
            }
        )
