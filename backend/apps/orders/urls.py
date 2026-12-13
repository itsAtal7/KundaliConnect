from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AddressViewSet,
    AdminOrderViewSet,
    AstrologerReviewListCreateView,
    AstrologerReviewModerationViewSet,
    CartItemDetailView,
    CartItemsView,
    CartMergeView,
    CartView,
    CheckoutView,
    OrderViewSet,
    ProductReviewListCreateView,
    ReviewModerationViewSet,
    TrackOrderView,
)

router = DefaultRouter()
router.register("addresses", AddressViewSet, basename="address")
router.register("orders", OrderViewSet, basename="order")
router.register("admin/orders", AdminOrderViewSet, basename="admin-order")
router.register("admin/reviews", ReviewModerationViewSet, basename="admin-review")
router.register(
    "astrologer/reviews",
    AstrologerReviewModerationViewSet,
    basename="astrologer-review-moderation",
)

urlpatterns = [
    path(
        "products/<slug:slug>/reviews/",
        ProductReviewListCreateView.as_view(),
        name="product-reviews",
    ),
    path(
        "astrologers/<slug:slug>/reviews/",
        AstrologerReviewListCreateView.as_view(),
        name="astrologer-reviews",
    ),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/", CartItemsView.as_view(), name="cart-items"),
    path("cart/items/<uuid:item_id>/", CartItemDetailView.as_view(), name="cart-item"),
    path("cart/merge/", CartMergeView.as_view(), name="cart-merge"),
    path("orders/checkout/", CheckoutView.as_view(), name="checkout"),
    path("track-order/", TrackOrderView.as_view(), name="track-order"),
    path("", include(router.urls)),
]
