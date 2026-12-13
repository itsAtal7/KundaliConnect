"""Choghadiya: eight day slots and eight night slots."""
from __future__ import annotations

from datetime import date, datetime

from .constants import (
    CHOGHADIYA_CYCLE,
    CHOGHADIYA_DAY_START,
    CHOGHADIYA_META,
    CHOGHADIYA_NIGHT_START,
)
from .core import time_object

AUSPICIOUS = {"Amrit", "Shubh", "Labh"}
NEUTRAL = {"Char"}


def _slot(name: str, start: datetime, end: datetime, base: date) -> dict:
    hindi, nature, planet, purpose = CHOGHADIYA_META[name]
    return {
        "name": name,
        "name_hi": hindi,
        "nature": nature,
        "nature_hi": {
            "Auspicious": "शुभ",
            "Neutral": "सामान्य",
            "Inauspicious": "अशुभ",
        }[nature],
        "planet": planet,
        "purpose": purpose,
        "auspicious": name in AUSPICIOUS,
        "neutral": name in NEUTRAL,
        "start": time_object(start, base),
        "end": time_object(end, base),
    }


def compute(payload: dict) -> dict:
    base = date.fromisoformat(payload["date"])
    sunrise = datetime.fromisoformat(payload["sun"]["sunrise"]["iso"])
    sunset = datetime.fromisoformat(payload["sun"]["sunset"]["iso"])
    next_sunrise = datetime.fromisoformat(payload["sun"]["next_sunrise"]["iso"])
    weekday = payload["panchang"]["vara"]["index"] - 1

    day_span = (sunset - sunrise) / 8
    night_span = (next_sunrise - sunset) / 8

    day_items = []
    start_name = CHOGHADIYA_DAY_START[weekday]
    position = CHOGHADIYA_CYCLE.index(start_name)
    for index in range(8):
        name = CHOGHADIYA_CYCLE[(position + index) % 7]
        start = sunrise + day_span * index
        day_items.append(_slot(name, start, start + day_span, base))

    night_items = []
    start_name = CHOGHADIYA_NIGHT_START[weekday]
    position = CHOGHADIYA_CYCLE.index(start_name)
    for index in range(8):
        name = CHOGHADIYA_CYCLE[(position + index * 5) % 7]
        start = sunset + night_span * index
        night_items.append(_slot(name, start, start + night_span, base))

    return {"day": day_items, "night": night_items}
