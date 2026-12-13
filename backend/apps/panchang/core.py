"""Panchang core: tithi, nakshatra, yoga, karana, vara, calendar and moon.

All values come from Swiss Ephemeris longitudes. Nothing is hardcoded except
the traditional names and lookup tables in :mod:`constants`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from . import astronomy as astro
from .constants import (
    AMAVASYA,
    AMAVASYA_HI,
    AYANAS,
    HINDU_MONTHS,
    HINDU_MONTHS_HI,
    KARANA_FIXED,
    KARANA_FIXED_HI,
    KARANA_MOVABLE,
    KARANA_MOVABLE_HI,
    MOON_PHASES,
    MONTH_BY_PURNIMA_SUN_SIGN,
    NAKSHATRA_LORDS,
    NAKSHATRAS,
    PLANET_NAMES_HI,
    NAKSHATRAS_HI,
    PAKSHA_NAMES,
    PAKSHA_NAMES_HI,
    RASHIS,
    RASHIS_EN,
    RASHIS_HI,
    RITUS,
    TITHI_NAMES,
    TITHI_NAMES_HI,
    VARA_NAMES,
    VARA_NAMES_HI,
    WEEKDAY_LORDS,
    WEEKDAY_LORDS_HI,
    WEEKDAY_NAMES,
    WEEKDAY_NAMES_HI,
    YOGAS,
    YOGAS_HI,
)

UTC = dt_timezone.utc
NAKSHATRA_SPAN = 360.0 / 27.0
GHATI_DAYS = 1.0 / 60.0
SIGN_SPAN = 30.0

MONTH_SYSTEMS = ("PURNIMANTA", "AMANTA")


# ── Small helpers ────────────────────────────────────────────────────────
def fmt_time(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    return moment.strftime("%I:%M %p")


def time_object(moment: datetime | None, base_day: date) -> dict | None:
    if moment is None:
        return None
    local = moment
    return {
        "iso": local.isoformat(),
        "time": fmt_time(local),
        "next_day": local.date() > base_day,
        "previous_day": local.date() < base_day,
        "date": local.date().isoformat(),
    }


def range_object(start: datetime | None, end: datetime | None, base_day: date) -> dict | None:
    if start is None or end is None:
        return None
    return {
        "start": time_object(start, base_day),
        "end": time_object(end, base_day),
        "duration_minutes": round((end - start).total_seconds() / 60),
    }


def _signed_diff(value: float, target: float) -> float:
    return ((value % 360.0) - (target % 360.0) + 180.0) % 360.0 - 180.0


def boundary(
    fn,
    target: float,
    jd_ref: float,
    direction: int,
    max_days: float = 32.0,
    mean_rate: float = 12.190749,
) -> float:
    """Find the nearest crossing of ``target`` before (direction -1) or after (+1).

    A mean-motion estimate gives the first guess, then a bracketed bisection
    confirms it. ``mean_rate`` is the average degrees per day of the angle used
    (about 12.19 for the Sun-Moon elongation, 13.18 for the Moon, 14.16 for
    yoga and 0.986 for the Sun alone).
    """
    offset = _signed_diff(fn(jd_ref), target)
    if abs(offset) < 1e-9:
        return jd_ref
    if direction > 0:
        delta = (360.0 - offset) % 360.0
    else:
        delta = -(offset % 360.0)
    if abs(delta) / mean_rate > max_days:
        raise ValueError(f"Element boundary not found for target {target}")
    guess = jd_ref + delta / mean_rate

    span = 1.0
    for _ in range(8):
        lo, hi = guess - span, guess + span
        d_lo = _signed_diff(fn(lo), target)
        d_hi = _signed_diff(fn(hi), target)
        if abs(d_lo - d_hi) < 90.0 and (d_lo < 0 <= d_hi or d_hi < 0 <= d_lo):
            for _ in range(48):
                mid = (lo + hi) / 2.0
                d_mid = _signed_diff(fn(mid), target)
                if (d_lo < 0) == (d_mid < 0):
                    lo, d_lo = mid, d_mid
                else:
                    hi = mid
            return (lo + hi) / 2.0
        span += 1.5
    raise ValueError(f"Element boundary not found for target {target}")


def _element(fn, period: float, jd_ref: float, mean_rate: float = 12.190749) -> tuple[int, float, float]:
    value = fn(jd_ref) % 360.0
    index = int(value // period)
    start = boundary(fn, index * period, jd_ref, -1, mean_rate=mean_rate)
    end = boundary(fn, (index + 1) * period, jd_ref, +1, mean_rate=mean_rate)
    return index, start, end


# ── Calendar helpers ─────────────────────────────────────────────────────
def sun_sign(jd: float) -> int:
    return int(astro.sun_longitude(jd) // SIGN_SPAN)


def _month_from_new_moon(jd_new_moon: float) -> str:
    """A lunar month is named for the solar month in which it begins.

    The new moon that opens Chaitra falls with the Sun in Pisces, so the
    month index is one ahead of the Sun's sidereal sign at that new moon.
    This rule is stable across years; taking the Sun's sign at the full moon
    drifts by a month because the lunar and solar months differ in length.
    """
    return MONTH_BY_PURNIMA_SUN_SIGN[(sun_sign(jd_new_moon) + 1) % 12]


def month_names(jd: float) -> tuple[str, str]:
    """Return (amanta, purnimanta) month names for a Julian day."""
    prev_new = boundary(astro.elongation, 0.0, jd, -1)
    next_full = boundary(astro.elongation, 180.0, jd, +1)
    full_new = boundary(astro.elongation, 0.0, next_full, -1)
    amanta = _month_from_new_moon(prev_new)
    purnimanta = _month_from_new_moon(full_new)
    return amanta, purnimanta


def _chaitra_start_jd(gregorian_year: int) -> float:
    """Julian day of Chaitra Shukla Pratipada for a Gregorian year."""
    start = astro.julian_day(datetime(gregorian_year, 3, 10, tzinfo=UTC))
    cursor = start
    for _ in range(4):
        full = boundary(astro.elongation, 180.0, cursor + 1.0, +1, max_days=45)
        if sun_sign(full) == 0:  # Chaitra purnima happens with the Sun in Aries
            new_moon = boundary(astro.elongation, 0.0, full, -1)
            return new_moon + 0.5
        cursor = full
    raise ValueError("Chaitra start not found")


def samvat_years(jd: float) -> tuple[int, int, int]:
    """Return (Vikram Samvat, Shaka Samvat, Hindu year start Gregorian year)."""
    moment = astro.from_julian_day(jd, "UTC")
    candidates = []
    for year in (moment.year, moment.year - 1):
        try:
            candidates.append((_chaitra_start_jd(year), year))
        except ValueError:  # pragma: no cover - defensive
            continue
    candidates.sort()
    start, year = candidates[-1]
    for start_jd, candidate_year in candidates:
        if start_jd <= jd:
            start, year = start_jd, candidate_year
    return year + 57, year - 78, year


def ayana_name(jd: float) -> str:
    sign = sun_sign(jd)
    return "UTTARAYANA" if sign in {9, 10, 11, 0, 1, 2} else "DAKSHINAYANA"


def ritu_key(month_name: str) -> str:
    index = HINDU_MONTHS.index(month_name) if month_name in HINDU_MONTHS else 0
    return RITUS[index // 2][0]


def moon_phase(elongation: float) -> tuple[str, str, int]:
    """Return (phase name, Hindi name, index 0..7)."""
    index = int(((elongation + 22.5) % 360.0) // 45.0)
    name, hindi = MOON_PHASES[index]
    return name, hindi, index


def _moon_illumination(elongation: float) -> float:
    import math

    return round((1 - math.cos(math.radians(elongation))) / 2 * 100, 1)


# ── Public API ───────────────────────────────────────────────────────────
def city_local_now(timezone_name: str) -> datetime:
    return datetime.now(ZoneInfo(timezone_name))


def compute_day(
    city: dict,
    day: date,
    *,
    ayanamsa: str = "LAHIRI",
    month_system: str = "PURNIMANTA",
) -> dict:
    """Calculate one full Panchang day for a city.

    ``city`` carries name, state, country, latitude, longitude, elevation and
    IANA timezone. The result is JSON-safe and is cached by the service layer.
    """
    month_system = (month_system or "PURNIMANTA").upper()
    if month_system not in MONTH_SYSTEMS:
        month_system = "PURNIMANTA"
    ayanamsa = (ayanamsa or "LAHIRI").upper()

    tz_name = city["timezone"]
    tz = ZoneInfo(tz_name)
    lat = float(city["latitude"])
    lon = float(city["longitude"])
    alt = float(city.get("elevation_m") or 0.0)

    astro.set_ayanamsa(ayanamsa)

    sunrise = astro.event_on_day(day, tz_name, astro.SUN, "rise", lat, lon, alt)
    sunset = astro.event_on_day(day, tz_name, astro.SUN, "set", lat, lon, alt)
    if sunrise is None or sunset is None:
        raise ValueError("Sunrise or sunset is not available for this location and date.")
    next_sunrise = astro.event_on_day(
        day + timedelta(days=1), tz_name, astro.SUN, "rise", lat, lon, alt
    )
    if next_sunrise is None:
        next_sunrise = sunrise + timedelta(days=1)

    moonrise = astro.event_on_day(day, tz_name, astro.MOON, "rise", lat, lon, alt)
    moonset = astro.event_on_day(day, tz_name, astro.MOON, "set", lat, lon, alt)

    jd_sunrise = astro.julian_day(sunrise)
    elong = astro.elongation(jd_sunrise)
    moon_lon = astro.moon_longitude(jd_sunrise)
    sun_lon = astro.sun_longitude(jd_sunrise)

    # ── Five limbs at sunrise ────────────────────────────────────────────
    tithi_index, tithi_start, tithi_end = _element(astro.elongation, 12.0, jd_sunrise)
    nak_index, nak_start, nak_end = _element(
        astro.moon_longitude, NAKSHATRA_SPAN, jd_sunrise, mean_rate=13.176396
    )

    def yoga_longitude(jd: float) -> float:
        return (astro.moon_longitude(jd) + astro.sun_longitude(jd)) % 360.0

    yoga_index, yoga_start, yoga_end = _element(
        yoga_longitude, NAKSHATRA_SPAN, jd_sunrise, mean_rate=14.162
    )
    karana_index, karana_start, karana_end = _element(astro.elongation, 6.0, jd_sunrise)

    paksha = "SHUKLA" if tithi_index < 15 else "KRISHNA"
    tithi_position = tithi_index % 15
    tithi_name = TITHI_NAMES[tithi_position]
    tithi_name_hi = TITHI_NAMES_HI[tithi_position]
    if tithi_index == 29:
        tithi_name, tithi_name_hi = AMAVASYA, AMAVASYA_HI

    def karana_name(index: int) -> tuple[str, str]:
        slot = index % 60
        if slot == 0:
            return KARANA_FIXED[0], KARANA_FIXED_HI[0]
        if slot == 57:
            return KARANA_FIXED[1], KARANA_FIXED_HI[1]
        if slot == 58:
            return KARANA_FIXED[2], KARANA_FIXED_HI[2]
        if slot == 59:
            return KARANA_FIXED[3], KARANA_FIXED_HI[3]
        movable = (slot - 1) % 7
        return KARANA_MOVABLE[movable], KARANA_MOVABLE_HI[movable]

    karana_current, karana_current_hi = karana_name(karana_index)
    karana_next, karana_next_hi = karana_name(karana_index + 1)
    next_tithi_index = (tithi_index + 1) % 30
    next_tithi_name = (
        AMAVASYA if next_tithi_index == 29 else TITHI_NAMES[next_tithi_index % 15]
    )
    next_tithi_name_hi = (
        AMAVASYA_HI
        if next_tithi_index == 29
        else TITHI_NAMES_HI[next_tithi_index % 15]
    )

    weekday = (sunrise.astimezone(tz).weekday() + 1) % 7  # Sunday = 0
    vara = {
        "index": weekday + 1,
        "name": VARA_NAMES[weekday],
        "name_hi": VARA_NAMES_HI[weekday],
        "english": WEEKDAY_NAMES[weekday],
        "english_hi": WEEKDAY_NAMES_HI[weekday],
        "lord": WEEKDAY_LORDS[weekday],
        "lord_hi": WEEKDAY_LORDS_HI[weekday],
    }

    pada = int((moon_lon - nak_index * NAKSHATRA_SPAN) // (NAKSHATRA_SPAN / 4)) + 1
    pada = max(1, min(4, pada))

    # ── Hindu calendar ──────────────────────────────────────────────────
    amanta_name, purnimanta_name = month_names(jd_sunrise)
    hindu_month = amanta_name if month_system == "AMANTA" else purnimanta_name
    vikram, shaka, samvat_year = samvat_years(jd_sunrise)
    ayana_key = ayana_name(jd_sunrise)
    ayana_en, ayana_hi = AYANAS[ayana_key]
    ritu_key_name = ritu_key(hindu_month)
    ritu = next((item for item in RITUS if item[0] == ritu_key_name), RITUS[0])
    month_index = HINDU_MONTHS.index(hindu_month)

    # ── Moon ────────────────────────────────────────────────────────────
    phase_name, phase_hi, phase_index = moon_phase(elong)
    moon_rashi = int(moon_lon // SIGN_SPAN)
    sun_rashi = int(sun_lon // SIGN_SPAN)
    panchak_active = 300.0 <= moon_lon < 360.0
    panchak = {"active": False, "start": None, "end": None}
    if panchak_active:
        panchak_start = boundary(
            astro.moon_longitude, 300.0, jd_sunrise, -1, max_days=6, mean_rate=13.176396
        )
        panchak_end = boundary(
            astro.moon_longitude, 0.0, jd_sunrise, +1, max_days=6, mean_rate=13.176396
        )
        panchak = {
            "active": True,
            "start": time_object(astro.from_julian_day(panchak_start, tz_name), day),
            "end": time_object(astro.from_julian_day(panchak_end, tz_name), day),
        }
    else:
        panchak = {"active": False, "start": None, "end": None}

    day_minutes = round((sunset - sunrise).total_seconds() / 60)
    night_minutes = round((next_sunrise - sunset).total_seconds() / 60)
    solar_noon = sunrise + (sunset - sunrise) / 2

    # Nakshatra windows that touch this Panchang day (sunrise to next sunrise).
    nakshatra_windows = []
    current_start, current_end = nak_start, nak_end
    current_index = nak_index
    limit_jd = astro.julian_day(next_sunrise)
    guard = 0
    while current_start < limit_jd and guard < 4:
        window_start = max(current_start, jd_sunrise)
        window_end = min(current_end, limit_jd)
        if window_end > window_start:
            nakshatra_windows.append(
                {
                    "index": current_index,
                    "name": NAKSHATRAS[current_index],
                    "start_jd": window_start,
                    "end_jd": window_end,
                }
            )
        current_index = (current_index + 1) % 27
        current_start = current_end
        current_end = boundary(
            astro.moon_longitude, (current_index + 1) * NAKSHATRA_SPAN,
            current_start + 0.01, +1, mean_rate=13.176396,
        )
        guard += 1

    return {
        "city": {
            "name": city["name"],
            "slug": city["slug"],
            "state": city.get("state", ""),
            "country": city.get("country", "India"),
            "latitude": float(city["latitude"]),
            "longitude": float(city["longitude"]),
            "timezone": tz_name,
        },
        "date": day.isoformat(),
        "date_display": sunrise.astimezone(tz).strftime("%A, %d %B %Y"),
        "timezone": tz_name,
        "ayanamsa": ayanamsa,
        "ayanamsa_value": round(astro.ayanamsa(jd_sunrise), 6),
        "month_system": month_system,
        "sun": {
            "sunrise": time_object(sunrise, day),
            "sunset": time_object(sunset, day),
            "moonrise": time_object(moonrise, day) if moonrise else None,
            "moonset": time_object(moonset, day) if moonset else None,
            "solar_noon": time_object(solar_noon, day),
            "day_duration_minutes": day_minutes,
            "night_duration_minutes": night_minutes,
            "next_sunrise": time_object(next_sunrise, day),
        },
        "moon": {
            "phase": phase_name,
            "phase_hi": phase_hi,
            "phase_index": phase_index,
            "illumination_percent": _moon_illumination(elong),
            "rashi": {
                "index": moon_rashi + 1,
                "name": RASHIS[moon_rashi],
                "name_hi": RASHIS_HI[moon_rashi],
                "english": RASHIS_EN[moon_rashi],
            },
            "nakshatra": {
                "index": nak_index + 1,
                "name": NAKSHATRAS[nak_index],
                "name_hi": NAKSHATRAS_HI[nak_index],
                "pada": pada,
                "lord": NAKSHATRA_LORDS[nak_index],
                "lord_hi": PLANET_NAMES_HI.get(NAKSHATRA_LORDS[nak_index], ""),
            },
            "sun_rashi": {
                "index": sun_rashi + 1,
                "name": RASHIS[sun_rashi],
                "name_hi": RASHIS_HI[sun_rashi],
                "english": RASHIS_EN[sun_rashi],
            },
        },
        "panchang": {
            "tithi": {
                "number": tithi_index + 1,
                "name": tithi_name,
                "name_hi": tithi_name_hi,
                "paksha": paksha,
                "paksha_name": PAKSHA_NAMES[paksha],
                "paksha_name_hi": PAKSHA_NAMES_HI[paksha],
                "start": time_object(astro.from_julian_day(tithi_start, tz_name), day),
                "end": time_object(astro.from_julian_day(tithi_end, tz_name), day),
                "next_name": next_tithi_name,
                "next_name_hi": next_tithi_name_hi,
            },
            "nakshatra": {
                "index": nak_index + 1,
                "name": NAKSHATRAS[nak_index],
                "name_hi": NAKSHATRAS_HI[nak_index],
                "pada": pada,
                "lord": NAKSHATRA_LORDS[nak_index],
                "lord_hi": PLANET_NAMES_HI.get(NAKSHATRA_LORDS[nak_index], ""),
                "start": time_object(astro.from_julian_day(nak_start, tz_name), day),
                "end": time_object(astro.from_julian_day(nak_end, tz_name), day),
                "next_name": NAKSHATRAS[(nak_index + 1) % 27],
                "next_name_hi": NAKSHATRAS_HI[(nak_index + 1) % 27],
            },
            "yoga": {
                "index": yoga_index + 1,
                "name": YOGAS[yoga_index],
                "name_hi": YOGAS_HI[yoga_index],
                "start": time_object(astro.from_julian_day(yoga_start, tz_name), day),
                "end": time_object(astro.from_julian_day(yoga_end, tz_name), day),
                "next_name": YOGAS[(yoga_index + 1) % 27],
                "next_name_hi": YOGAS_HI[(yoga_index + 1) % 27],
            },
            "karana": {
                "index": karana_index + 1,
                "name": karana_current,
                "name_hi": karana_current_hi,
                "start": time_object(astro.from_julian_day(karana_start, tz_name), day),
                "end": time_object(astro.from_julian_day(karana_end, tz_name), day),
                "next_name": karana_next,
                "next_name_hi": karana_next_hi,
            },
            "vara": vara,
        },
        "hindu_calendar": {
            "vikram_samvat": vikram,
            "shaka_samvat": shaka,
            "samvat_start_year": samvat_year,
            "hindu_month": hindu_month,
            "hindu_month_hi": HINDU_MONTHS_HI[month_index],
            "hindu_month_index": month_index + 1,
            "amanta_month": amanta_name,
            "amanta_month_hi": HINDU_MONTHS_HI[HINDU_MONTHS.index(amanta_name)],
            "purnimanta_month": purnimanta_name,
            "purnimanta_month_hi": HINDU_MONTHS_HI[HINDU_MONTHS.index(purnimanta_name)],
            "paksha": paksha,
            "paksha_name": PAKSHA_NAMES[paksha],
            "paksha_name_hi": PAKSHA_NAMES_HI[paksha],
            "ritu": {"name": ritu[0], "name_hi": ritu[1], "english": ritu[2]},
            "ayana": {
                "key": ayana_key,
                "name": ayana_en,
                "name_hi": ayana_hi,
            },
        },
        "panchak": panchak,
        "bhadra": {
            "active": karana_current == "Vishti",
            "start": time_object(astro.from_julian_day(karana_start, tz_name), day)
            if karana_current == "Vishti"
            else None,
            "end": time_object(astro.from_julian_day(karana_end, tz_name), day)
            if karana_current == "Vishti"
            else None,
        },
    }
