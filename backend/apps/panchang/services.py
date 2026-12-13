"""Panchang service layer: caching, storage and API-ready payloads."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Max
from django.utils import timezone

from apps.common.exceptions import NotFound, APIError

from . import choghadiya, festivals as festival_rules, muhurat
from .core import compute_day
from .models import Festival, PanchangCity, PanchangDay, PanchangTradition

CACHE_VERSION = "v3"
DAY_CACHE_SECONDS = 60 * 60 * 24 * 30
MONTH_CACHE_SECONDS = 60 * 60 * 24 * 7
CITY_CACHE_SECONDS = 60 * 60
MIN_DATE = date(1900, 1, 1)
MAX_DATE = date(2100, 12, 31)


def city_dict(city: PanchangCity) -> dict:
    return {
        "name": city.name,
        "slug": city.slug,
        "state": city.state,
        "state_code": city.state_code,
        "country": city.country,
        "latitude": float(city.latitude),
        "longitude": float(city.longitude),
        "elevation_m": float(city.elevation_m or 0),
        "timezone": city.timezone,
    }


def city_public(city: PanchangCity) -> dict:
    data = city_dict(city)
    data.pop("elevation_m", None)
    data["is_popular"] = city.is_popular
    return data


def get_city(slug: str | None) -> PanchangCity:
    queryset = PanchangCity.objects.filter(is_active=True)
    if slug:
        city = queryset.filter(slug=slug).first()
    else:
        city = queryset.filter(slug="ujjain").first() or queryset.first()
    if city is None:
        raise NotFound("City not found.")
    return city


def find_city(value: str) -> PanchangCity | None:
    value = (value or "").strip()
    if not value:
        return None
    return (
        PanchangCity.objects.filter(is_active=True, slug=value).first()
        or PanchangCity.objects.filter(is_active=True, name__iexact=value).first()
    )


def city_options(query: str = "", state: str = "", popular: bool = False) -> list[dict]:
    key = f"panchang:{CACHE_VERSION}:cities:{query}:{state}:{popular}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    queryset = PanchangCity.objects.filter(is_active=True)
    if query:
        queryset = queryset.filter(name__icontains=query)
    if state:
        queryset = queryset.filter(state__iexact=state)
    if popular:
        queryset = queryset.filter(is_popular=True)
    data = [city_public(city) for city in queryset]
    cache.set(key, data, CITY_CACHE_SECONDS)
    return data


def default_ayanamsa() -> str:
    tradition = (
        PanchangTradition.objects.filter(is_active=True, is_default=True).first()
        or PanchangTradition.objects.filter(is_active=True).first()
    )
    return tradition.ayanamsa if tradition else "LAHIRI"


def default_month_system() -> str:
    tradition = (
        PanchangTradition.objects.filter(is_active=True, is_default=True).first()
        or PanchangTradition.objects.filter(is_active=True).first()
    )
    return tradition.month_system if tradition else "PURNIMANTA"


def resolve_tradition(code: str | None) -> PanchangTradition | None:
    if not code:
        return (
            PanchangTradition.objects.filter(is_active=True, is_default=True).first()
            or PanchangTradition.objects.filter(is_active=True).first()
        )
    tradition = PanchangTradition.objects.filter(is_active=True, code=code).first()
    if tradition is None:
        raise APIError("Unknown Panchang tradition.", code="VALIDATION_ERROR")
    return tradition


def resolve_settings(ayanamsa: str | None, month_system: str | None, tradition_code: str | None) -> tuple[str, str]:
    tradition = resolve_tradition(tradition_code)
    chosen_ayanamsa = (ayanamsa or (tradition.ayanamsa if tradition else None) or default_ayanamsa()).upper()
    chosen_month = (month_system or (tradition.month_system if tradition else None) or default_month_system()).upper()
    if chosen_ayanamsa not in dict(PanchangTradition.Ayanamsa.choices):
        raise APIError("Unknown ayanamsa.", code="VALIDATION_ERROR")
    if chosen_month not in dict(PanchangTradition.MonthSystem.choices):
        raise APIError("Unknown month system.", code="VALIDATION_ERROR")
    return chosen_ayanamsa, chosen_month


def parse_date(value: str | None, tz_name: str) -> date:
    if not value:
        return datetime.now(ZoneInfo(tz_name)).date()
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise APIError("Use the date format YYYY-MM-DD.", code="VALIDATION_ERROR")
    if parsed < MIN_DATE or parsed > MAX_DATE:
        raise APIError("Panchang is available for dates between 1900 and 2100.", code="VALIDATION_ERROR")
    return parsed


def _festival_version() -> str:
    key = f"panchang:{CACHE_VERSION}:festival-version"
    cached = cache.get(key)
    if cached is None:
        stamp = Festival.objects.aggregate(stamp=Max("updated_at"))["stamp"]
        cached = stamp.isoformat() if stamp else "none"
        cache.set(key, cached, 60)
    return cached


def core_day(city: PanchangCity, day: date, ayanamsa: str, month_system: str) -> dict:
    """Calculate and persist one day without festivals, then reuse it."""
    key = f"panchang:{CACHE_VERSION}:core:{city.slug}:{day}:{ayanamsa}:{month_system}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    row = PanchangDay.objects.filter(
        city=city, date=day, ayanamsa=ayanamsa, month_system=month_system
    ).first()
    if row is not None:
        cache.set(key, row.payload, DAY_CACHE_SECONDS)
        return row.payload

    try:
        payload = compute_day(city_dict(city), day, ayanamsa=ayanamsa, month_system=month_system)
    except ValueError as exc:
        raise APIError(str(exc), code="CALCULATION_ERROR") from exc

    PanchangDay.objects.update_or_create(
        city=city,
        date=day,
        ayanamsa=ayanamsa,
        month_system=month_system,
        defaults={"payload": payload, "computed_at": timezone.now()},
    )
    cache.set(key, payload, DAY_CACHE_SECONDS)
    return payload


def daily_panchang(
    city: PanchangCity,
    day: date,
    *,
    ayanamsa: str | None = None,
    month_system: str | None = None,
    tradition_code: str | None = None,
    include_festivals: bool = True,
) -> dict:
    chosen_ayanamsa, chosen_month = resolve_settings(ayanamsa, month_system, tradition_code)
    key = (
        f"panchang:{CACHE_VERSION}:day:{city.slug}:{day}:{chosen_ayanamsa}:"
        f"{chosen_month}:{_festival_version() if include_festivals else 'plain'}"
    )
    cached = cache.get(key)
    if cached is not None:
        return cached

    payload = dict(core_day(city, day, chosen_ayanamsa, chosen_month))
    timings = muhurat.timings(payload)
    payload["auspicious"] = timings["auspicious"]
    payload["inauspicious"] = timings["inauspicious"]
    payload["choghadiya"] = choghadiya.compute(payload)

    if include_festivals:
        active = list(Festival.objects.filter(is_active=True))
        payload["festivals"] = festival_rules.festivals_on(
            city_dict(city), day, chosen_ayanamsa, active, city.state
        )
    else:
        payload["festivals"] = []

    payload["generated_at"] = timezone.now().isoformat()
    cache.set(key, payload, DAY_CACHE_SECONDS)
    return payload


def _summary(payload: dict) -> dict:
    tithi = payload["panchang"]["tithi"]
    return {
        "date": payload["date"],
        "weekday": payload["panchang"]["vara"]["english"],
        "weekday_hi": payload["panchang"]["vara"]["english_hi"],
        "tithi": tithi["name"],
        "tithi_hi": tithi["name_hi"],
        "paksha": tithi["paksha"],
        "nakshatra": payload["panchang"]["nakshatra"]["name"],
        "nakshatra_hi": payload["panchang"]["nakshatra"]["name_hi"],
        "yoga": payload["panchang"]["yoga"]["name"],
        "karana": payload["panchang"]["karana"]["name"],
        "hindu_month": payload["hindu_calendar"]["hindu_month"],
        "hindu_month_hi": payload["hindu_calendar"]["hindu_month_hi"],
        "sunrise": payload["sun"]["sunrise"]["time"],
        "sunset": payload["sun"]["sunset"]["time"],
        "festivals": [item["name"] for item in payload.get("festivals", [])],
        "is_purnima": tithi["number"] == 15 and tithi["paksha"] == "SHUKLA",
        "is_amavasya": tithi["number"] == 30,
    }


def monthly_panchang(
    city: PanchangCity,
    year: int,
    month: int,
    *,
    ayanamsa: str | None = None,
    month_system: str | None = None,
    tradition_code: str | None = None,
) -> dict:
    chosen_ayanamsa, chosen_month = resolve_settings(ayanamsa, month_system, tradition_code)
    key = f"panchang:{CACHE_VERSION}:month:{city.slug}:{year}:{month}:{chosen_ayanamsa}:{chosen_month}:{_festival_version()}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    try:
        first = date(year, month, 1)
    except ValueError:
        raise APIError("Choose a valid month.", code="VALIDATION_ERROR")
    if first < MIN_DATE or first > MAX_DATE:
        raise APIError("Panchang is available for dates between 1900 and 2100.", code="VALIDATION_ERROR")
    if month == 12:
        following = date(year + 1, 1, 1)
    else:
        following = date(year, month + 1, 1)
    days = []
    cursor = first
    while cursor < following:
        payload = daily_panchang(
            city,
            cursor,
            ayanamsa=chosen_ayanamsa,
            month_system=chosen_month,
            include_festivals=True,
        )
        days.append(_summary(payload))
        cursor += timedelta(days=1)

    data = {
        "city": city_public(city),
        "year": year,
        "month": month,
        "ayanamsa": chosen_ayanamsa,
        "month_system": chosen_month,
        "days": days,
    }
    cache.set(key, data, MONTH_CACHE_SECONDS)
    return data


def festival_occurrences(
    city: PanchangCity,
    year: int,
    *,
    month: int | None = None,
    ayanamsa: str | None = None,
    month_system: str | None = None,
    tradition_code: str | None = None,
) -> list[dict]:
    chosen_ayanamsa, chosen_month = resolve_settings(ayanamsa, month_system, tradition_code)
    key = (
        f"panchang:{CACHE_VERSION}:festivals:{city.slug}:{year}:{month}:"
        f"{chosen_ayanamsa}:{chosen_month}:{_festival_version()}"
    )
    cached = cache.get(key)
    if cached is not None:
        return cached

    if year < MIN_DATE.year or year > MAX_DATE.year:
        raise APIError("Panchang is available for dates between 1900 and 2100.", code="VALIDATION_ERROR")
    active = list(Festival.objects.filter(is_active=True))
    start = date(year, month, 1) if month else date(year, 1, 1)
    end = date(year + 1, 1, 1) if not month else (
        date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    )
    if month is not None and not 1 <= month <= 12:
        raise APIError("Choose a valid month.", code="VALIDATION_ERROR")

    found = []
    cursor = start
    while cursor < end:
        try:
            ctx = festival_rules.day_context(city_dict(city), cursor, chosen_ayanamsa)
        except ValueError:
            cursor += timedelta(days=1)
            continue
        for festival in active:
            item = festival_rules.for_context(festival, ctx, city.state)
            if item is not None:
                item["city"] = city.slug
                found.append(item)
        cursor += timedelta(days=1)
    found.sort(key=lambda row: (row["date"], row["name"]))
    cache.set(key, found, MONTH_CACHE_SECONDS)
    return found


def upcoming_festivals(city: PanchangCity, day: date, days: int = 30, limit: int = 8) -> list[dict]:
    """Look ahead a few weeks without calculating the whole year."""
    key = f"panchang:{CACHE_VERSION}:upcoming:{city.slug}:{day}:{days}:{limit}:{_festival_version()}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    active = list(Festival.objects.filter(is_active=True))
    data = city_dict(city)
    upcoming: list[dict] = []
    for offset in range(days + 1):
        cursor = day + timedelta(days=offset)
        try:
            ctx = festival_rules.day_context(data, cursor, default_ayanamsa())
        except ValueError:
            continue
        for festival in active:
            item = festival_rules.for_context(festival, ctx, city.state)
            if item is not None:
                upcoming.append(item)
    upcoming.sort(key=lambda row: (row["date"], row["name"]))
    upcoming = upcoming[:limit]
    cache.set(key, upcoming, 60 * 60 * 6)
    return upcoming
