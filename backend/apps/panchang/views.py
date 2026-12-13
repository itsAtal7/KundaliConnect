from datetime import date, datetime
from zoneinfo import ZoneInfo

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import APIError

from .models import Festival, PanchangTradition
from .services import (
    city_options,
    daily_panchang,
    default_ayanamsa,
    default_month_system,
    festival_occurrences,
    get_city,
    monthly_panchang,
    parse_date,
    resolve_settings,
    upcoming_festivals,
)


def _ok(request, data, message="OK", cache_seconds=300):
    response = Response({"success": True, "message": message, "data": data})
    response["Cache-Control"] = f"public, max-age={cache_seconds}"
    return response


def _int(value, name, default=None):
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        raise APIError(f"{name} must be a number.", code="VALIDATION_ERROR")


class PanchangCityListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        popular = request.query_params.get("popular") in {"1", "true", "True"}
        data = city_options(
            query=request.query_params.get("q", "").strip(),
            state=request.query_params.get("state", "").strip(),
            popular=popular,
        )
        return _ok(request, data, cache_seconds=3600)


class PanchangTraditionListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        rows = PanchangTradition.objects.filter(is_active=True)
        data = [
            {
                "code": row.code,
                "name": row.name,
                "ayanamsa": row.ayanamsa,
                "month_system": row.month_system,
                "is_default": row.is_default,
                "notes": row.notes,
            }
            for row in rows
        ]
        if not data:
            data = [
                {
                    "code": "drik-lahiri-purnimanta",
                    "name": "Drik Ganita · Lahiri · Purnimanta",
                    "ayanamsa": "LAHIRI",
                    "month_system": "PURNIMANTA",
                    "is_default": True,
                    "notes": "",
                }
            ]
        return _ok(request, data, cache_seconds=3600)


class DailyPanchangView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        city = get_city(request.query_params.get("city"))
        day = parse_date(request.query_params.get("date"), city.timezone)
        payload = daily_panchang(
            city,
            day,
            ayanamsa=request.query_params.get("ayanamsa") or None,
            month_system=request.query_params.get("month_system") or None,
            tradition_code=request.query_params.get("tradition") or None,
        )
        days = _int(request.query_params.get("upcoming_days"), "upcoming_days", 30)
        days = max(0, min(days or 0, 120))
        payload["upcoming_festivals"] = (
            upcoming_festivals(city, day, days=days) if days else []
        )
        return _ok(request, payload, cache_seconds=1800)


class MonthlyPanchangView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        city = get_city(request.query_params.get("city"))
        today = datetime.now(ZoneInfo(city.timezone)).date()
        year = _int(request.query_params.get("year"), "year", today.year)
        month = _int(request.query_params.get("month"), "month", today.month)
        payload = monthly_panchang(
            city,
            year,
            month,
            ayanamsa=request.query_params.get("ayanamsa") or None,
            month_system=request.query_params.get("month_system") or None,
            tradition_code=request.query_params.get("tradition") or None,
        )
        return _ok(request, payload, cache_seconds=1800)


class FestivalListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        city = get_city(request.query_params.get("city"))
        today = datetime.now(ZoneInfo(city.timezone)).date()
        year = _int(request.query_params.get("year"), "year", today.year)
        month_raw = request.query_params.get("month")
        month = _int(month_raw, "month", None) if month_raw else None
        if month is not None and not 1 <= month <= 12:
            raise APIError("Choose a valid month.", code="VALIDATION_ERROR")
        data = festival_occurrences(
            city,
            year,
            month=month,
            ayanamsa=request.query_params.get("ayanamsa") or None,
            month_system=request.query_params.get("month_system") or None,
            tradition_code=request.query_params.get("tradition") or None,
        )
        return _ok(
            request,
            {"city": city.slug, "year": year, "month": month, "festivals": data},
            cache_seconds=1800,
        )


class FestivalDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        city = get_city(request.query_params.get("city"))
        today = datetime.now(ZoneInfo(city.timezone)).date()
        year = _int(request.query_params.get("year"), "year", today.year)
        festival = Festival.objects.filter(slug=slug, is_active=True).first()
        if festival is None:
            raise APIError("Festival not found.", code="NOT_FOUND")
        rows = [row for row in festival_occurrences(city, year) if row["slug"] == slug]
        data = {
            "slug": festival.slug,
            "name": festival.name,
            "name_hi": festival.name_hi or festival.name,
            "description": festival.description,
            "description_hi": festival.description_hi or festival.description,
            "is_vrat": festival.is_vrat,
            "regions": festival.regions,
            "regional_notes": festival.regional_notes,
            "occurrences": [
                {
                    "date": row["date"],
                    "puja_timing": row["puja_timing"],
                    "timing_basis": row["timing_basis"],
                }
                for row in rows
            ],
            "city": city.slug,
            "year": year,
        }
        return _ok(request, data, cache_seconds=1800)


class MuhuratView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        city = get_city(request.query_params.get("city"))
        day = parse_date(request.query_params.get("date"), city.timezone)
        payload = daily_panchang(
            city,
            day,
            ayanamsa=request.query_params.get("ayanamsa") or None,
            month_system=request.query_params.get("month_system") or None,
            tradition_code=request.query_params.get("tradition") or None,
        )
        data = {
            "date": payload["date"],
            "city": payload["city"],
            "auspicious": payload["auspicious"],
            "inauspicious": payload["inauspicious"],
            "sunrise": payload["sun"]["sunrise"],
            "sunset": payload["sun"]["sunset"],
        }
        return _ok(request, data, cache_seconds=1800)


class ChoghadiyaView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        city = get_city(request.query_params.get("city"))
        day = parse_date(request.query_params.get("date"), city.timezone)
        payload = daily_panchang(
            city,
            day,
            ayanamsa=request.query_params.get("ayanamsa") or None,
            month_system=request.query_params.get("month_system") or None,
            tradition_code=request.query_params.get("tradition") or None,
        )
        data = {
            "date": payload["date"],
            "city": payload["city"],
            "day": payload["choghadiya"]["day"],
            "night": payload["choghadiya"]["night"],
            "sunrise": payload["sun"]["sunrise"],
            "sunset": payload["sun"]["sunset"],
        }
        return _ok(request, data, cache_seconds=1800)


class PanchangOptionsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        data = {
            "default_ayanamsa": default_ayanamsa(),
            "default_month_system": default_month_system(),
            "today": date.today().isoformat(),
            "earliest_date": "1900-01-01",
            "latest_date": "2100-12-31",
        }
        return _ok(request, data, cache_seconds=3600)
