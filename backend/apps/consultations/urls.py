from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ConsultationBookingViewSet,
    ConsultationCategoryViewSet,
    ConsultationServiceViewSet,
    ExpireHoldsView,
)

router = DefaultRouter()
router.register(
    "consultation-categories",
    ConsultationCategoryViewSet,
    basename="consultation-category",
)
router.register("consultations", ConsultationServiceViewSet, basename="consultation")
router.register("bookings", ConsultationBookingViewSet, basename="booking")

urlpatterns = [
    path("admin/expire-holds/", ExpireHoldsView.as_view(), name="expire-holds"),
    path("", include(router.urls)),
]
