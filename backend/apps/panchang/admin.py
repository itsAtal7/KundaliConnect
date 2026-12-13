from django.contrib import admin

from .models import Festival, PanchangCity, PanchangDay, PanchangTradition


@admin.register(PanchangCity)
class PanchangCityAdmin(admin.ModelAdmin):
    list_display = ("name", "state", "country", "latitude", "longitude", "timezone", "is_popular", "is_active")
    list_filter = ("state", "is_popular", "is_active")
    search_fields = ("name", "state", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("sort_order", "name")


@admin.register(PanchangTradition)
class PanchangTraditionAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "ayanamsa", "month_system", "is_default", "is_active")
    list_filter = ("ayanamsa", "month_system", "is_active")
    search_fields = ("name", "code")


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "is_solar",
        "month_name",
        "paksha",
        "tithi",
        "timing_basis",
        "is_vrat",
        "is_active",
    )
    list_filter = ("is_solar", "is_vrat", "is_active", "month_system", "paksha")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PanchangDay)
class PanchangDayAdmin(admin.ModelAdmin):
    list_display = ("city", "date", "ayanamsa", "month_system", "computed_at")
    list_filter = ("ayanamsa", "month_system", "city")
    search_fields = ("city__name",)
    date_hierarchy = "date"
    readonly_fields = ("payload", "computed_at")
