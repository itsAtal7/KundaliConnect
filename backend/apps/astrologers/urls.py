from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminAstrologerVerifyView,
    AstrologerSlotsView,
    AstrologerViewSet,
    AvailabilityViewSet,
    ExceptionViewSet,
    MyProfileView,
)

router = DefaultRouter()
router.register("astrologers", AstrologerViewSet, basename="astrologer")

urlpatterns = [
    path("astrologers/profile/", MyProfileView.as_view(), name="astrologer-profile"),
    path(
        "astrologers/availability/",
        AvailabilityViewSet.as_view({"get": "list", "post": "create"}),
        name="astrologer-availability",
    ),
    path(
        "astrologers/availability/<uuid:pk>/",
        AvailabilityViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
        ),
        name="astrologer-availability-detail",
    ),
    path(
        "astrologers/exceptions/",
        ExceptionViewSet.as_view({"get": "list", "post": "create"}),
        name="astrologer-exceptions",
    ),
    path(
        "astrologers/exceptions/<uuid:pk>/",
        ExceptionViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
        ),
        name="astrologer-exception-detail",
    ),
    path(
        "astrologers/<slug:slug>/slots/",
        AstrologerSlotsView.as_view(),
        name="astrologer-slots",
    ),
    path(
        "admin/astrologers/<uuid:astrologer_id>/verify/",
        AdminAstrologerVerifyView.as_view(),
        name="admin-astrologer-verify",
    ),
    path("", include(router.urls)),
]
