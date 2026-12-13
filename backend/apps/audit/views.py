from rest_framework import generics, serializers

from apps.common.permissions import IsSuperAdmin

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True)

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor_email",
            "actor_role",
            "action",
            "entity_type",
            "entity_id",
            "before",
            "after",
            "ip_address",
            "request_id",
            "created_at",
        )
        read_only_fields = fields


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("actor")

    def get_queryset(self):
        qs = super().get_queryset()
        action = self.request.query_params.get("action")
        entity_type = self.request.query_params.get("entity_type")
        if action:
            qs = qs.filter(action=action)
        if entity_type:
            qs = qs.filter(entity_type=entity_type)
        return qs
