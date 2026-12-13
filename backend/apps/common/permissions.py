"""Role gates and object-scope permission classes (PERMISSIONS.md §5).

These classes enforce server-side authorization. Querysets must additionally be
scoped; a permission class alone never protects data.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import User


def _role(user):
    return getattr(user, "role", None)


def _is_admin(user):
    return bool(getattr(user, "is_authenticated", False)) and _role(user) == User.Role.SUPER_ADMIN


def _is_astrologer(user):
    return bool(getattr(user, "is_authenticated", False)) and _role(user) == User.Role.ASTROLOGER


def _is_customer(user):
    return bool(getattr(user, "is_authenticated", False)) and _role(user) == User.Role.CUSTOMER


class IsSuperAdmin(BasePermission):
    message = "Only the platform administrator may perform this action."

    def has_permission(self, request, view):
        return _is_admin(request.user)


class IsAstrologer(BasePermission):
    message = "Only astrologer accounts may perform this action."

    def has_permission(self, request, view):
        return _is_astrologer(request.user)


class IsCustomer(BasePermission):
    message = "Only customer accounts may perform this action."

    def has_permission(self, request, view):
        return _is_customer(request.user)


class IsAstrologerOrAdmin(BasePermission):
    message = "Only astrologers or the platform administrator may perform this action."

    def has_permission(self, request, view):
        return _is_astrologer(request.user) or _is_admin(request.user)


class IsOwnerOrAdmin(BasePermission):
    """Object must expose ``owner``/``user``/``customer`` or define ``owner_field``."""

    message = "You do not have access to this record."

    def has_object_permission(self, request, view, obj):
        if _is_admin(request.user):
            return True
        field = getattr(view, "owner_field", "user")
        owner = obj
        for part in field.split("."):
            owner = getattr(owner, part, None)
        return owner is not None and owner == request.user


class IsAssignedAstrologerOrAdmin(BasePermission):
    """Astrologer assigned to the booking/conversation, or the admin."""

    message = "This record is assigned to another astrologer."

    def has_object_permission(self, request, view, obj):
        if _is_admin(request.user):
            return True
        if not _is_astrologer(request.user):
            return False
        astrologer = getattr(obj, "astrologer", None)
        return astrologer is not None and getattr(astrologer, "user_id", None) == request.user.id


class IsConversationParticipant(BasePermission):
    """Conversation membership check; used on REST and (Phase 5) WebSocket."""

    message = "Conversation not found."

    def has_object_permission(self, request, view, obj):
        user = request.user
        participant_ids = {
            getattr(obj, "customer_id", None),
            getattr(getattr(obj, "astrologer", None), "user_id", None),
        }
        return user.is_authenticated and user.id in participant_ids


class ReadOnlyOrAstrologerOrAdmin(BasePermission):
    """Public catalogue reads; writes restricted to astrologers and the admin."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return _is_astrologer(request.user) or _is_admin(request.user)


class IsVerifiedCustomer(BasePermission):
    """Customers must have verified email before booking or paying."""

    message = "Please verify your email address before continuing."

    def has_permission(self, request, view):
        user = request.user
        return _is_customer(user) and getattr(user, "is_email_verified", False)
