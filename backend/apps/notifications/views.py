from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.utils import timezone

from .models import Notification, NotificationPreference
from .serializers import NotificationPreferenceSerializer, NotificationSerializer


class NotificationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        queryset = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(is_read=False)
        return queryset


class UnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Chat messages have their own badge, so they must not inflate this count.
        count = (
            Notification.objects.filter(user=request.user, is_read=False)
            .exclude(type="chat.message")
            .count()
        )
        return Response({"success": True, "message": "OK", "data": {"unread": count}})


class MarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        notification = Notification.objects.filter(pk=pk, user=request.user).first()
        if notification is None:
            return Response(
                {
                    "success": False,
                    "message": "Notification not found.",
                    "code": "NOT_FOUND",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at", "updated_at"])
        return Response(
            {
                "success": True,
                "message": "Notification marked read.",
                "data": NotificationSerializer(notification).data,
            }
        )


class NotificationPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def _instance(self, user):
        preference, _ = NotificationPreference.objects.get_or_create(user=user)
        return preference

    def get(self, request):
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": NotificationPreferenceSerializer(
                    self._instance(request.user)
                ).data,
            }
        )

    def patch(self, request):
        serializer = NotificationPreferenceSerializer(
            self._instance(request.user), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Preferences saved.",
                "data": serializer.data,
            }
        )


class MarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(
            user=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        return Response(
            {
                "success": True,
                "message": "All notifications marked read.",
                "data": {"updated": updated},
            }
        )
