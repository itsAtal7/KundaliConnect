"""Swiss Ephemeris wrapper.

This module is the only place that talks to Swiss Ephemeris. It knows nothing
about tithis, festivals or traditions: it returns Julian days and ecliptic
longitudes in the sidereal zodiac.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import swisseph as swe

EPHE_PATH = Path(__file__).resolve().parent / "ephe"
swe.set_ephe_path(str(EPHE_PATH))

SUN = swe.SUN
MOON = swe.MOON

AYANAMSA_MODES = {
    "LAHIRI": swe.SIDM_LAHIRI,
    "RAMAN": swe.SIDM_RAMAN,
    "KRISHNAMURTI": swe.SIDM_KRISHNAMURTI,
    "YUKTESHWAR": swe.SIDM_YUKTESHWAR,
}

_SIDEREAL_FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
_TROPICAL_FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED


def set_ayanamsa(ayanamsa: str) -> None:
    mode = AYANAMSA_MODES.get((ayanamsa or "LAHIRI").upper(), swe.SIDM_LAHIRI)
    swe.set_sid_mode(mode)


def julian_day(moment: datetime) -> float:
    """Julian day for an aware datetime (converted to UTC)."""
    utc = moment.astimezone(dt_timezone.utc)
    hour = (
        utc.hour
        + utc.minute / 60
        + utc.second / 3600
        + utc.microsecond / 3_600_000_000
    )
    return swe.julday(utc.year, utc.month, utc.day, hour, swe.GREG_CAL)


def from_julian_day(jd: float, tz_name: str) -> datetime:
    year, month, day, hour = swe.revjul(jd, swe.GREG_CAL)
    base = datetime(year, month, day, tzinfo=dt_timezone.utc)
    return (base + timedelta(hours=hour)).astimezone(ZoneInfo(tz_name))


def _longitude(jd: float, body: int, sidereal: bool) -> float:
    flags = _SIDEREAL_FLAGS if sidereal else _TROPICAL_FLAGS
    result = swe.calc_ut(jd, body, flags)
    # pyswisseph returns ((lon, lat, dist, speed...), retflag).
    values = result[0] if isinstance(result[0], (tuple, list)) else result
    return values[0] % 360.0


def sun_longitude(jd: float, *, sidereal: bool = True) -> float:
    return _longitude(jd, SUN, sidereal)


def moon_longitude(jd: float, *, sidereal: bool = True) -> float:
    return _longitude(jd, MOON, sidereal)


def elongation(jd: float) -> float:
    """Moon minus Sun, 0..360. Zero is the new moon."""
    return (moon_longitude(jd) - sun_longitude(jd)) % 360.0


def ayanamsa(jd: float) -> float:
    return swe.get_ayanamsa_ut(jd)


@lru_cache(maxsize=256)
def _rise_set(jd_start: float, body: int, event: int, lat: float, lon: float, alt: float):
    geopos = (lon, lat, alt)
    try:
        result = swe.rise_trans(
            jd_start, body, event, geopos, 0.0, 0.0, swe.FLG_SWIEPH
        )
    except TypeError:  # older pyswisseph signature
        result = swe.rise_trans(jd_start, body, event, geopos)
    flag, times = result
    # Swiss Ephemeris returns 0 on success and a negative code when no event
    # occurs in the search window.
    if flag != 0 or not times:
        return None
    return float(times[0])


def rise(jd_start: float, body: int, lat: float, lon: float, alt: float, event: str):
    """Return the first rise/set after ``jd_start`` or ``None``."""
    code = swe.CALC_RISE if event == "rise" else swe.CALC_SET
    return _rise_set(float(jd_start), int(body), code, float(lat), float(lon), float(alt))


def local_midnight_utc(day: date, tz_name: str) -> datetime:
    tz = ZoneInfo(tz_name)
    return datetime.combine(day, time(0, 0), tzinfo=tz).astimezone(dt_timezone.utc)


def event_on_day(
    day: date,
    tz_name: str,
    body: int,
    kind: str,
    lat: float,
    lon: float,
    alt: float = 0.0,
) -> datetime | None:
    """Sun/Moon rise or set whose local date is ``day``."""
    start = local_midnight_utc(day - timedelta(days=1), tz_name)
    jd = julian_day(start)
    moment = rise(jd, body, lat, lon, alt, kind)
    if moment is None:
        return None
    local = from_julian_day(moment, tz_name)
    if local.date() != day:
        # The event searched from the previous midnight may belong to the day
        # before; look once more from this midnight.
        moment2 = rise(julian_day(local_midnight_utc(day, tz_name)), body, lat, lon, alt, kind)
        if moment2 is None:
            return None
        local2 = from_julian_day(moment2, tz_name)
        if local2.date() != day:
            return None
        return local2
    return local


def next_event(
    moment: datetime,
    tz_name: str,
    body: int,
    kind: str,
    lat: float,
    lon: float,
    alt: float = 0.0,
) -> datetime | None:
    jd = julian_day(moment)
    value = rise(jd, body, lat, lon, alt, kind)
    if value is None:
        return None
    return from_julian_day(value, tz_name)
