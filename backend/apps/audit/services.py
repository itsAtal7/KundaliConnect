from .models import AuditLog


def _client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or None


def record(
    *,
    actor,
    action: str,
    entity_type: str,
    entity_id: str = "",
    request=None,
    before=None,
    after=None,
):
    """Append an audit entry; never raises into the calling business flow."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        actor_role=getattr(actor, "role", "") or "",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        before=before,
        after=after,
        ip_address=_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:400] if request else ""),
        request_id=getattr(request, "request_id", "") if request else "",
    )
