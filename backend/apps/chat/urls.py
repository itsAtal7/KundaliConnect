from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AttachmentDownloadView,
    ConversationViewSet,
    WsTicketView,
)

router = DefaultRouter()
router.register("conversations", ConversationViewSet, basename="conversation")

urlpatterns = [
    path("chat/ws-ticket/", WsTicketView.as_view(), name="chat-ws-ticket"),
    path(
        "conversations/<uuid:conversation_id>/messages/<uuid:message_id>/attachment/",
        AttachmentDownloadView.as_view(),
        name="chat-attachment",
    ),
    path("", include(router.urls)),
]
