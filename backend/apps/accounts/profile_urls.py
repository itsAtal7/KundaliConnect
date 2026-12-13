from django.urls import path

from .profile_views import AddressViewSet, CustomerProfileView

urlpatterns = [
    path(
        "customers/profile/",
        CustomerProfileView.as_view(),
        name="customer-profile",
    ),
    path(
        "addresses/",
        AddressViewSet.as_view({"get": "list", "post": "create"}),
        name="address-list",
    ),
    path(
        "addresses/<uuid:pk>/",
        AddressViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
        ),
        name="address-detail",
    ),
    path(
        "addresses/<uuid:pk>/set-default/",
        AddressViewSet.as_view({"post": "set_default"}),
        name="address-set-default",
    ),
]
