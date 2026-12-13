"""Festival and vrat observance rules.

The rules here are deliberately separate from the astronomical calculations.
A festival is a rule (month + paksha + tithi, or a solar ingress) and is matched
against the calculated Panchang day.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import astronomy as astro
from .core import boundary, fmt_time, month_names, sun_sign

TITHI_INDEX = {
    ("SHUKLA", 15): 14,
    ("KRISHNA", 15): 29,
}


def tithi_index_at(jd: float) -> int:
    return int(astro.elongation(jd) // 12)


def target_tithi(paksha: str, tithi: int) -> int:
    if paksha == "KRISHNA":
        return 15 + (tithi - 1)
    return tithi - 1


def _local_midnight(day: date, tz_name: str) -> datetime:
    return datetime.combine(day, time(0, 0), tzinfo=ZoneInfo(tz_name))


def day_context(city: dict, day: date, ayanamsa: str = "LAHIRI") -> dict:
    """The few facts festival rules need for one civil date."""
    astro.set_ayanamsa(ayanamsa)
    tz_name = city["timezone"]
    lat = float(city["latitude"])
    lon = float(city["longitude"])
    alt = float(city.get("elevation_m") or 0.0)

    sunrise = astro.event_on_day(day, tz_name, astro.SUN, "rise", lat, lon, alt)
    sunset = astro.event_on_day(day, tz_name, astro.SUN, "set", lat, lon, alt)
    if sunrise is None or sunset is None:
        raise ValueError("Sunrise or sunset is not available for this location and date.")
    next_sunrise = astro.event_on_day(
        day + timedelta(days=1), tz_name, astro.SUN, "rise", lat, lon, alt
    ) or sunrise

    midday = sunrise + (sunset - sunrise) / 2
    midnight = _local_midnight(day + timedelta(days=1), tz_name)

    jd_sunrise = astro.julian_day(sunrise)
    amanta, purnimanta = month_names(jd_sunrise)

    # Solar ingress during this Panchang day (sunrise to next sunrise).
    start_sign = sun_sign(jd_sunrise)
    end_sign = sun_sign(astro.julian_day(next_sunrise))
    ingress = None
    if end_sign != start_sign:
        next_sign = (start_sign + 1) % 12
        jd_next_sunrise = astro.julian_day(next_sunrise)
        try:
            jd_event = boundary(
                astro.sun_longitude,
                next_sign * 30.0,
                jd_next_sunrise,
                -1,
                mean_rate=0.9856,
            )
        except ValueError:
            jd_event = None
        if jd_event is not None and jd_sunrise <= jd_event <= jd_next_sunrise:
            ingress = next_sign

    return {
        "date": day,
        "tz": tz_name,
        "sunrise": sunrise,
        "sunset": sunset,
        "next_sunrise": next_sunrise,
        "midday": midday,
        "midnight": midnight,
        "tithi": {
            "SUNRISE": tithi_index_at(jd_sunrise),
            "MIDDAY": tithi_index_at(astro.julian_day(midday)),
            "PRADOSH": tithi_index_at(astro.julian_day(sunset + timedelta(minutes=72))),
            "NISHITA": tithi_index_at(astro.julian_day(midnight)),
        },
        "amanta": amanta,
        "purnimanta": purnimanta,
        "ingress": ingress,
    }


def _tithi_window(jd_ref: float, index: int) -> tuple[datetime, datetime]:
    start = boundary(astro.elongation, index * 12.0, jd_ref, -1)
    end = boundary(astro.elongation, (index + 1) * 12.0, jd_ref, +1)
    return start, end


def _puja_window(ctx: dict, festival) -> dict | None:
    if festival.is_solar or festival.tithi is None:
        return None
    paksha = festival.paksha
    if paksha == "BOTH":
        shukla = target_tithi("SHUKLA", festival.tithi)
        krishna = target_tithi("KRISHNA", festival.tithi)
        active = [value for value in (shukla, krishna) if ctx["tithi"][festival.timing_basis] == value]
        if not active:
            return None
        index = active[0]
    else:
        index = target_tithi(paksha, festival.tithi)

    start_jd, end_jd = _tithi_window(astro.julian_day(ctx["sunrise"]), index)
    start = astro.from_julian_day(start_jd, ctx["tz"])
    end = astro.from_julian_day(end_jd, ctx["tz"])

    basis = festival.timing_basis
    if basis == "MIDDAY":
        lo, hi = ctx["midday"] - timedelta(minutes=48), ctx["midday"] + timedelta(minutes=48)
    elif basis == "PRADOSH":
        lo, hi = ctx["sunset"], ctx["sunset"] + timedelta(hours=2, minutes=24)
    elif basis == "NISHITA":
        lo, hi = ctx["midnight"] - timedelta(minutes=48), ctx["midnight"] + timedelta(minutes=48)
    else:
        lo, hi = ctx["sunrise"], ctx["next_sunrise"]

    start = max(start, lo)
    end = min(end, hi)
    if end <= start:
        return None
    return {
        "start": start.isoformat(),
        "start_time": fmt_time(start),
        "end": end.isoformat(),
        "end_time": fmt_time(end),
        "next_day": end.date() > ctx["date"],
    }


def matches(festival, ctx: dict) -> bool:
    if festival.is_solar:
        return festival.solar_sign is not None and ctx["ingress"] == festival.solar_sign
    month = ctx["amanta"] if festival.month_system == "AMANTA" else ctx["purnimanta"]
    if festival.month_name and month != festival.month_name:
        return False
    active_tithi = ctx["tithi"][festival.timing_basis]
    if festival.paksha == "BOTH":
        return active_tithi in {
            target_tithi("SHUKLA", festival.tithi or 1),
            target_tithi("KRISHNA", festival.tithi or 1),
        }
    return active_tithi == target_tithi(festival.paksha, festival.tithi or 1)


def for_context(festival, ctx: dict, city_state: str = "") -> dict | None:
    if not matches(festival, ctx):
        return None
    window = _puja_window(ctx, festival)
    regions = festival.regions or []
    return {
        "id": str(festival.id),
        "name": festival.name,
        "name_hi": festival.name_hi or festival.name,
        "slug": festival.slug,
        "description": festival.description,
        "description_hi": festival.description_hi or festival.description,
        "date": ctx["date"].isoformat(),
        "is_vrat": festival.is_vrat,
        "type": "Vrat" if festival.is_vrat else "Festival",
        "timing_basis": festival.timing_basis,
        "puja_timing": window,
        "regions": regions,
        "regional_notes": festival.regional_notes,
        "is_regional_for_city": bool(regions and city_state in regions),
    }


def festivals_on(city: dict, day: date, ayanamsa: str, festivals, city_state: str = "") -> list[dict]:
    ctx = day_context(city, day, ayanamsa)
    found = []
    for festival in festivals:
        item = for_context(festival, ctx, city_state)
        if item is not None:
            found.append(item)
    return found
