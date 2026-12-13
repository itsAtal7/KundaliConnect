from django.urls import include, path

from apps.accounts.admin_portal import AdminUserViewSet
from apps.accounts.views import (
    admin_astrologer_activate,
    admin_astrologer_create,
    admin_astrologer_suspend,
)
from apps.astrologers.admin_portal import AdminAstrologerProfileViewSet
from apps.content.views import AdminSettingsView

urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("", include("apps.accounts.profile_urls")),
    path("", include("apps.catalogue.urls")),
    path("", include("apps.astrologers.urls")),
    path("", include("apps.consultations.urls")),
    path("", include("apps.pooja.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.chat.urls")),
    path("", include("apps.dashboards.urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.content.urls")),
    path("", include("apps.panchang.urls")),
    path("admin/", include("apps.audit.urls")),
    path("admin/astrologers/", admin_astrologer_create),
    path("admin/astrologers/<uuid:user_id>/activate/", admin_astrologer_activate),
    path("admin/astrologers/<uuid:user_id>/suspend/", admin_astrologer_suspend),
    # Super Admin portal: user directory, astrologer directory and settings.
    path(
        "admin/users/",
        AdminUserViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-user-list",
    ),
    path(
        "admin/users/<uuid:pk>/",
        AdminUserViewSet.as_view({"get": "retrieve"}),
        name="admin-user-detail",
    ),
    path(
        "admin/users/<uuid:pk>/suspend/",
        AdminUserViewSet.as_view({"post": "suspend"}),
        name="admin-user-suspend",
    ),
    path(
        "admin/users/<uuid:pk>/activate/",
        AdminUserViewSet.as_view({"post": "activate"}),
        name="admin-user-activate",
    ),
    path(
        "admin/users/<uuid:pk>/send-verification/",
        AdminUserViewSet.as_view({"post": "send_verification"}),
        name="admin-user-send-verification",
    ),
    path(
        "admin/astrologer-profiles/",
        AdminAstrologerProfileViewSet.as_view({"get": "list"}),
        name="admin-astrologer-profile-list",
    ),
    path(
        "admin/astrologer-profiles/<uuid:pk>/",
        AdminAstrologerProfileViewSet.as_view({"get": "retrieve"}),
        name="admin-astrologer-profile-detail",
    ),
    path(
        "admin/astrologer-profiles/<uuid:pk>/verify/",
        AdminAstrologerProfileViewSet.as_view({"post": "verify"}),
        name="admin-astrologer-profile-verify",
    ),
    path("settings/admin/", AdminSettingsView.as_view(), name="admin-settings"),
]
