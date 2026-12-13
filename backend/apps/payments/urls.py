from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminRefundViewSet,
    PaymentDetailView,
    PaymentListView,
    RazorpayWebhookView,
    RetryPaymentView,
    VerifyPaymentView,
)

router = DefaultRouter()
router.register("admin/refunds", AdminRefundViewSet, basename="admin-refund")

urlpatterns = [
    path("payments/", PaymentListView.as_view(), name="payment-list"),
    path("payments/<uuid:pk>/", PaymentDetailView.as_view(), name="payment-detail"),
    path(
        "payments/<uuid:pk>/verify/",
        VerifyPaymentView.as_view(),
        name="payment-verify",
    ),
    path(
        "payments/<uuid:pk>/retry/",
        RetryPaymentView.as_view(),
        name="payment-retry",
    ),
    path("webhooks/razorpay/", RazorpayWebhookView.as_view(), name="razorpay-webhook"),
    path("", include(router.urls)),
]
