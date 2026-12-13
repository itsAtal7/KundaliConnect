"""Panchang calculation checks against a published Drik Panchang day.

Reference: Drik Panchang, Nashik, 13 December 2026 (Lahiri ayanamsa, Purnimanta).
"""
from datetime import date, datetime

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from . import astronomy as astro
from .core import compute_day
from .models import Festival, PanchangCity
from .services import daily_panchang, monthly_panchang

NASHIK = {
    "name": "Nashik",
    "slug": "nashik",
    "state": "Maharashtra",
    "country": "India",
    "latitude": 19.9975,
    "longitude": 73.7898,
    "elevation_m": 0,
    "timezone": "Asia/Kolkata",
}


def minutes(value: str) -> int:
    """Convert a 12-hour clock label such as 07:01 AM into minutes."""
    clock, meridiem = value.split(" ")
    hour, minute = (int(part) for part in clock.split(":"))
    if meridiem == "PM" and hour != 12:
        hour += 12
    if meridiem == "AM" and hour == 12:
        hour = 0
    return hour * 60 + minute


class CalculationAccuracyTests(TestCase):
    """Drik Panchang prints sunrise to the minute; ±2 min is the usual spread
    between Swiss Ephemeris limb/refraction settings and Drik's convention."""

    def setUp(self):
        astro.set_ayanamsa("LAHIRI")
        self.day = compute_day(NASHIK, date(2026, 12, 13))

    def assertTimeClose(self, actual: str, reference: str, tolerance: int = 2):
        difference = abs(minutes(actual) - minutes(reference))
        self.assertLessEqual(difference, tolerance, f"{actual} is not within {tolerance} min of {reference}")

    def test_sunrise_sunset_and_moon_times(self):
        self.assertTimeClose(self.day["sun"]["sunrise"]["time"], "07:01 AM")
        self.assertTimeClose(self.day["sun"]["sunset"]["time"], "05:57 PM")
        # Moonrise conventions differ by a few minutes between references.
        self.assertTimeClose(self.day["sun"]["moonrise"]["time"], "10:18 AM", tolerance=6)
        self.assertTimeClose(self.day["sun"]["moonset"]["time"], "09:32 PM", tolerance=6)
        self.assertAlmostEqual(self.day["sun"]["day_duration_minutes"], 656, delta=2)
        self.assertAlmostEqual(self.day["sun"]["night_duration_minutes"], 784, delta=2)

    def test_five_limbs_and_weekday(self):
        panchang = self.day["panchang"]
        self.assertEqual(panchang["tithi"]["name"], "Chaturthi")
        self.assertEqual(panchang["tithi"]["paksha"], "SHUKLA")
        self.assertTimeClose(panchang["tithi"]["end"]["time"], "04:47 PM")
        self.assertEqual(panchang["nakshatra"]["name"], "Shravana")
        self.assertEqual(panchang["yoga"]["name"], "Dhruva")
        self.assertTimeClose(panchang["yoga"]["end"]["time"], "12:15 PM")
        self.assertEqual(panchang["karana"]["name"], "Vishti")
        self.assertEqual(panchang["vara"]["english"], "Sunday")
        self.assertEqual(panchang["vara"]["name"], "Raviwara")

    def test_hindu_calendar(self):
        calendar = self.day["hindu_calendar"]
        self.assertEqual(calendar["vikram_samvat"], 2083)
        self.assertEqual(calendar["shaka_samvat"], 1948)
        self.assertEqual(calendar["amanta_month"], "Margashirsha")
        self.assertEqual(calendar["purnimanta_month"], "Margashirsha")
        self.assertEqual(calendar["ritu"]["name"], "Hemanta")
        self.assertEqual(calendar["ayana"]["key"], "DAKSHINAYANA")
        self.assertEqual(self.day["moon"]["rashi"]["name"], "Makara")

    def test_ayanamsa_matches_reference(self):
        self.assertAlmostEqual(self.day["ayanamsa_value"], 24.240269, delta=0.01)


class PanchangAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_panchang")

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.city = PanchangCity.objects.get(slug="nashik")

    def test_city_search(self):
        response = self.client.get("/api/v1/panchang/cities/?q=ujj")
        self.assertEqual(response.status_code, 200)
        names = [row["name"] for row in response.data["data"]]
        self.assertIn("Ujjain", names)

    def test_daily_panchang_is_guest_accessible_and_complete(self):
        response = self.client.get(
            "/api/v1/panchang/daily/?city=nashik&date=2026-12-13"
        )
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data["data"]
        for key in (
            "panchang",
            "sun",
            "moon",
            "hindu_calendar",
            "auspicious",
            "inauspicious",
            "choghadiya",
            "festivals",
        ):
            self.assertIn(key, data)
        keys = {item["key"] for item in data["auspicious"]}
        self.assertTrue({"brahma", "abhijit", "godhuli", "amrit", "vijaya"} <= keys)
        blocked = {item["key"] for item in data["inauspicious"]}
        self.assertTrue({"rahu", "yamaganda", "gulika", "dur"} <= blocked)
        self.assertEqual(len(data["choghadiya"]["day"]), 8)
        self.assertEqual(len(data["choghadiya"]["night"]), 8)

    def assertTimeClose(self, actual: str, reference: str, tolerance: int = 2):
        self.assertLessEqual(abs(minutes(actual) - minutes(reference)), tolerance, f"{actual} vs {reference}")

    def test_rahu_and_abhijit_match_reference(self):
        data = daily_panchang(self.city, date(2026, 12, 13))
        rahu = next(item for item in data["inauspicious"] if item["key"] == "rahu")
        self.assertTimeClose(rahu["start"]["time"], "04:35 PM")
        self.assertTimeClose(rahu["end"]["time"], "05:57 PM")
        abhijit = next(item for item in data["auspicious"] if item["key"] == "abhijit")
        self.assertTimeClose(abhijit["start"]["time"], "12:07 PM")
        self.assertTimeClose(abhijit["end"]["time"], "12:51 PM")
        brahma = next(item for item in data["auspicious"] if item["key"] == "brahma")
        self.assertTimeClose(brahma["start"]["time"], "05:16 AM")
        self.assertTimeClose(brahma["end"]["time"], "06:09 AM")
        dur = [item for item in data["inauspicious"] if item["key"] == "dur"][0]
        self.assertTimeClose(dur["start"]["time"], "04:30 PM")
        self.assertTimeClose(dur["end"]["time"], "05:13 PM")

    def test_varjyam_matches_reference(self):
        data = daily_panchang(self.city, date(2026, 12, 13))
        varjyam = next(item for item in data["inauspicious"] if item["key"] == "varjyam")
        self.assertTimeClose(varjyam["start"]["time"], "10:42 AM", tolerance=4)
        self.assertTimeClose(varjyam["end"]["time"], "12:30 PM", tolerance=4)

    def test_city_changes_the_calculation(self):
        ujjain = PanchangCity.objects.get(slug="ujjain")
        nashik = daily_panchang(self.city, date(2026, 12, 13))
        ujjain_day = daily_panchang(ujjain, date(2026, 12, 13))
        self.assertNotEqual(
            nashik["sun"]["sunrise"]["time"], ujjain_day["sun"]["sunrise"]["time"]
        )

    def test_daily_panchang_is_stored_and_reused(self):
        from .models import PanchangDay

        daily_panchang(self.city, date(2026, 12, 13))
        daily_panchang(self.city, date(2026, 12, 13))
        self.assertEqual(
            PanchangDay.objects.filter(city=self.city, date=date(2026, 12, 13)).count(),
            1,
        )

    def test_monthly_panchang(self):
        data = monthly_panchang(self.city, 2026, 12)
        self.assertEqual(len(data["days"]), 31)
        self.assertEqual(data["days"][12]["date"], "2026-12-13")
        self.assertEqual(data["days"][12]["tithi"], "Chaturthi")

    def test_festivals_and_solar_ingress(self):
        response = self.client.get("/api/v1/panchang/festivals/?city=ujjain&year=2027&month=1")
        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data["data"]["festivals"]
        makar = [row for row in rows if row["slug"] == "makar-sankranti"]
        self.assertEqual(len(makar), 1)
        self.assertIn(makar[0]["date"], {"2027-01-14", "2027-01-15"})

    def test_festival_detail_returns_occurrences(self):
        festival = Festival.objects.get(slug="diwali")
        response = self.client.get(
            f"/api/v1/panchang/festivals/{festival.slug}/?city=ujjain&year=2026"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["data"]["occurrences"]), 1)

    def test_choghadiya_endpoint(self):
        response = self.client.get(
            "/api/v1/panchang/choghadiya/?city=ujjain&date=2026-12-13"
        )
        self.assertEqual(response.status_code, 200)
        day = response.data["data"]["day"]
        self.assertEqual(day[0]["name"], "Udveg")
        self.assertEqual(day[1]["name"], "Char")

    def test_invalid_date_is_rejected(self):
        response = self.client.get("/api/v1/panchang/daily/?city=ujjain&date=1800-01-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")

    def test_no_panchang_rows_are_hardcoded(self):
        # The same date in two cities must not share payloads.
        ujjain = daily_panchang(PanchangCity.objects.get(slug="ujjain"), date(2026, 12, 13))
        delhi = daily_panchang(PanchangCity.objects.get(slug="delhi"), date(2026, 12, 13))
        self.assertNotEqual(ujjain["sun"]["sunrise"]["time"], delhi["sun"]["sunrise"]["time"])
