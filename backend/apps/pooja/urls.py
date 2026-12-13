from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PoojaBookingViewSet, PoojaCategoryViewSet, PoojaServiceViewSet

router = DefaultRouter()
router.register("pooja-categories", PoojaCategoryViewSet, basename="pooja-category")
router.register("pooja-services", PoojaServiceViewSet, basename="pooja-service")
router.register("pooja-bookings", PoojaBookingViewSet, basename="pooja-booking")

urlpatterns = [path("", include(router.urls))]
