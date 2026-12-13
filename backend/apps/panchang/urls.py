from django.urls import path

from .views import (
    ChoghadiyaView,
    DailyPanchangView,
    FestivalDetailView,
    FestivalListView,
    MonthlyPanchangView,
    MuhuratView,
    PanchangCityListView,
    PanchangOptionsView,
    PanchangTraditionListView,
)

urlpatterns = [
    path("panchang/options/", PanchangOptionsView.as_view(), name="panchang-options"),
    path("panchang/cities/", PanchangCityListView.as_view(), name="panchang-cities"),
    path("panchang/traditions/", PanchangTraditionListView.as_view(), name="panchang-traditions"),
    path("panchang/daily/", DailyPanchangView.as_view(), name="panchang-daily"),
    path("panchang/monthly/", MonthlyPanchangView.as_view(), name="panchang-monthly"),
    path("panchang/festivals/", FestivalListView.as_view(), name="panchang-festivals"),
    path("panchang/festivals/<slug:slug>/", FestivalDetailView.as_view(), name="panchang-festival-detail"),
    path("panchang/muhurat/", MuhuratView.as_view(), name="panchang-muhurat"),
    path("panchang/choghadiya/", ChoghadiyaView.as_view(), name="panchang-choghadiya"),
]
