"""Auspicious and inauspicious windows.

Rules used here are the classical sunrise/sunset divisions. They are kept apart
from the astronomical layer and from the festival observance rules.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import astronomy as astro
from .constants import (
    AMRIT_GHATIKAS,
    DUR_MUHURTA_DAY,
    DUR_MUHURTA_NIGHT,
    GULIKA_SEGMENT,
    NAKSHATRAS,
    RAHU_SEGMENT,
    VARJYAM_GHATIKAS,
    YAMAGANDA_SEGMENT,
)
from .core import NAKSHATRA_SPAN, boundary, range_object, time_object

TITLES = {
    "brahma": ("Brahma Muhurat", "ब्रह्म मुहूर्त"),
    "abhijit": ("Abhijit Muhurat", "अभिजीत मुहूर्त"),
    "godhuli": ("Godhuli Muhurat", "गोधूलि मुहूर्त"),
    "amrit": ("Amrit Kaal", "अमृत काल"),
    "vijaya": ("Vijaya Muhurat", "विजय मुहूर्त"),
    "rahu": ("Rahu Kaal", "राहु काल"),
    "yamaganda": ("Yamaganda", "यमगंड"),
    "gulika": ("Gulika Kaal", "गुलिक काल"),
    "dur": ("Dur Muhurat", "दुर्मुहूर्त"),
    "varjyam": ("Varjyam", "वर्ज्यम"),
    "panchak": ("Panchak", "पंचक"),
    "bhadra": ("Bhadra", "भद्रा"),
}

NOTES = {
    "brahma": (
        "Last two muhurtas of the night, before sunrise. Traditionally used for prayer and study.",
        "सूर्योदय से पहले रात्रि के अंतिम दो मुहूर्त। जप और अध्ययन के लिए शुभ।",
    ),
    "abhijit": (
        "The eighth muhurta of the day, around solar noon.",
        "दिन का आठवाँ मुहूर्त, लगभग मध्याह्न।",
    ),
    "godhuli": (
        "The cow-dust hour around sunset.",
        "सूर्यास्त के आसपास की गोधूलि बेला।",
    ),
    "amrit": (
        "Four ghatis of the current nakshatra, favourable for new work.",
        "वर्तमान नक्षत्र के चार घटी, नए कार्य के लिए शुभ।",
    ),
    "vijaya": (
        "The eleventh muhurta of the day, good for victory and journeys.",
        "दिन का ग्यारहवाँ मुहूर्त, विजय और यात्रा के लिए शुभ।",
    ),
    "rahu": ("One eighth of the daylight span, avoided for new work.", "दिन के आठ भागों में राहु काल, नए कार्य से बचें।"),
    "yamaganda": ("One eighth of the daylight span, avoided for new work.", "दिन के आठ भागों में यमगंड, नए कार्य से बचें।"),
    "gulika": ("One eighth of the daylight span, avoided for new work.", "दिन के आठ भागों में गुलिक काल, नए कार्य से बचें।"),
    "dur": ("A muhurta of the day or night avoided for auspicious work.", "दिन या रात्रि का दुर्मुहूर्त।"),
    "varjyam": ("Four ghatis of the nakshatra, avoided for new beginnings.", "नक्षत्र की चार घटी, नए कार्य से बचें।"),
    "panchak": ("The Moon is in the last five nakshatras. Avoid new auspicious work.", "चंद्रमा अंतिम पाँच नक्षत्रों में है। नए शुभ कार्य से बचें।"),
    "bhadra": ("Vishti karana. Traditionally avoided for auspicious work.", "विष्टि करण (भद्रा)। शुभ कार्य से बचें।"),
}


def _item(key: str, start: datetime | None, end: datetime | None, base: date, note: str | None = None) -> dict | None:
    if start is None or end is None:
        return None
    title, title_hi = TITLES[key]
    note_en, note_hi = NOTES[key]
    return {
        "key": key,
        "title": title,
        "title_hi": title_hi,
        "start": time_object(start, base),
        "end": time_object(end, base),
        "range": range_object(start, end, base),
        "note": note or note_en,
        "note_hi": note_hi,
    }


def _nakshatra_windows(payload: dict) -> list[dict]:
    sun = payload["sun"]
    sunrise = datetime.fromisoformat(sun["sunrise"]["iso"])
    next_sunrise = datetime.fromisoformat(sun["next_sunrise"]["iso"])
    jd_sunrise = astro.julian_day(sunrise)
    jd_limit = astro.julian_day(next_sunrise)
    index = payload["panchang"]["nakshatra"]["index"] - 1
    start = boundary(
        astro.moon_longitude, index * NAKSHATRA_SPAN, jd_sunrise, -1, mean_rate=13.176396
    )
    windows = []
    for _ in range(4):
        end = boundary(
            astro.moon_longitude,
            (index + 1) * NAKSHATRA_SPAN,
            start + 0.01,
            +1,
            mean_rate=13.176396,
        )
        lo = max(start, jd_sunrise)
        hi = min(end, jd_limit)
        if hi > lo:
            windows.append(
                {
                    "index": index,
                    "name": NAKSHATRAS[index],
                    "start": astro.from_julian_day(lo, payload["timezone"]),
                    "end": astro.from_julian_day(hi, payload["timezone"]),
                    "origin": astro.from_julian_day(start, payload["timezone"]),
                    "span": end - start,
                }
            )
        index = (index + 1) % 27
        start = end
    return windows


def ghati_windows(payload: dict, table: list[int], key: str) -> list[dict]:
    base = date.fromisoformat(payload["date"])
    items = []
    for window in _nakshatra_windows(payload):
        span = window["span"]
        offset = table[window["index"]] / 60.0
        # Ghatis are counted from the Moon's entry into the star, not from
        # sunrise, so scale from the true nakshatra start.
        start = window["origin"] + timedelta(days=span * offset)
        end = window["origin"] + timedelta(days=span * (offset + 4.0 / 60.0))
        base_day = base
        if start.date() != base_day and end.date() != base_day:
            continue
        item = _item(key, start, end, base_day)
        if item is not None:
            items.append(item)
    return items


def timings(payload: dict) -> dict:
    """Return the auspicious and inauspicious windows for a computed day."""
    base = date.fromisoformat(payload["date"])
    sun = payload["sun"]
    sunrise = datetime.fromisoformat(sun["sunrise"]["iso"])
    sunset = datetime.fromisoformat(sun["sunset"]["iso"])
    next_sunrise = datetime.fromisoformat(sun["next_sunrise"]["iso"])
    weekday = payload["panchang"]["vara"]["index"] - 1  # Sunday = 0

    day_span = sunset - sunrise
    night_span = next_sunrise - sunset
    day_muhurta = day_span / 15
    night_muhurta = night_span / 15

    auspicious = []
    for item in (
        _item("brahma", sunrise - 2 * night_muhurta, sunrise - night_muhurta, base),
        _item("abhijit", sunrise + 7 * day_muhurta, sunrise + 8 * day_muhurta, base),
        _item("godhuli", sunset - timedelta(minutes=12), sunset + timedelta(minutes=12), base),
        _item("vijaya", sunrise + 10 * day_muhurta, sunrise + 11 * day_muhurta, base),
    ):
        if item is not None:
            auspicious.append(item)
    auspicious.extend(ghati_windows(payload, AMRIT_GHATIKAS, "amrit"))

    inauspicious = []
    eighth = day_span / 8
    for key, segment in (
        ("rahu", RAHU_SEGMENT[weekday]),
        ("yamaganda", YAMAGANDA_SEGMENT[weekday]),
        ("gulika", GULIKA_SEGMENT[weekday]),
    ):
        start = sunrise + (segment - 1) * eighth
        item = _item(key, start, start + eighth, base)
        if item is not None:
            inauspicious.append(item)

    for number in DUR_MUHURTA_DAY.get(weekday, []):
        start = sunrise + (number - 1) * day_muhurta
        item = _item("dur", start, start + day_muhurta, base)
        if item is not None:
            inauspicious.append(item)
    for number in DUR_MUHURTA_NIGHT.get(weekday, []):
        start = sunset + (number - 1) * night_muhurta
        item = _item("dur", start, start + night_muhurta, base)
        if item is not None:
            inauspicious.append(item)

    inauspicious.extend(ghati_windows(payload, VARJYAM_GHATIKAS, "varjyam"))

    if payload.get("bhadra", {}).get("active"):
        start = max(
            datetime.fromisoformat(payload["bhadra"]["start"]["iso"]), sunrise
        )
        end = datetime.fromisoformat(payload["bhadra"]["end"]["iso"])
        item = _item("bhadra", start, end, base, note="Vishti karana. Avoid starting auspicious work.")
        if item is not None:
            inauspicious.append(item)

    panchak = payload.get("panchak", {})
    if panchak.get("active"):
        start = datetime.fromisoformat(panchak["start"]["iso"])
        end = datetime.fromisoformat(panchak["end"]["iso"])
        item = _item("panchak", start, end, base)
        if item is not None:
            inauspicious.append(item)

    inauspicious.sort(key=lambda row: row["start"]["iso"])
    return {"auspicious": auspicious, "inauspicious": inauspicious}
