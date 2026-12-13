from django.urls import path

from .views import AdminDashboardView, AstrologerView, CustomerDashboardView

urlpatterns = [
    path("dashboard/admin/", AdminDashboardView.as_view(), name="dashboard-admin"),
    path(
        "dashboard/astrologer/",
        AstrologerView.as_view(),
        name="dashboard-astrologer",
    ),
    path(
        "dashboard/customer/",
        CustomerDashboardView.as_view(),
        name="dashboard-customer",
    ),
]
