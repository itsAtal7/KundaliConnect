"""Traditional Panchang vocabulary and the fixed lookup tables.

Only names and classical tables live here. Every time and angle is calculated
by :mod:`apps.panchang.astronomy` and :mod:`apps.panchang.core`.
"""

# ── Tithi ────────────────────────────────────────────────────────────────
TITHI_NAMES = [
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Purnima",
]

TITHI_NAMES_HI = [
    "प्रतिपदा",
    "द्वितीया",
    "तृतीया",
    "चतुर्थी",
    "पंचमी",
    "षष्ठी",
    "सप्तमी",
    "अष्टमी",
    "नवमी",
    "दशमी",
    "एकादशी",
    "द्वादशी",
    "त्रयोदशी",
    "चतुर्दशी",
    "पूर्णिमा",
]

AMAVASYA = "Amavasya"
AMAVASYA_HI = "अमावस्या"

PAKSHA_NAMES = {"SHUKLA": "Shukla Paksha", "KRISHNA": "Krishna Paksha"}
PAKSHA_NAMES_HI = {"SHUKLA": "शुक्ल पक्ष", "KRISHNA": "कृष्ण पक्ष"}

# ── Nakshatra ────────────────────────────────────────────────────────────
NAKSHATRAS = [
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
]

NAKSHATRAS_HI = [
    "अश्विनी",
    "भरणी",
    "कृत्तिका",
    "रोहिणी",
    "मृगशिरा",
    "आर्द्रा",
    "पुनर्वसु",
    "पुष्य",
    "आश्लेषा",
    "मघा",
    "पूर्वा फाल्गुनी",
    "उत्तरा फाल्गुनी",
    "हस्त",
    "चित्रा",
    "स्वाति",
    "विशाखा",
    "अनुराधा",
    "ज्येष्ठा",
    "मूल",
    "पूर्वाषाढ़ा",
    "उत्तराषाढ़ा",
    "श्रवण",
    "धनिष्ठा",
    "शतभिषा",
    "पूर्वा भाद्रपद",
    "उत्तरा भाद्रपद",
    "रेवती",
]

# Nakshatra ruled by each planet; used only for display context.
PLANET_NAMES_HI = {
    "Sun": "सूर्य",
    "Moon": "चंद्र",
    "Mars": "मंगल",
    "Mercury": "बुध",
    "Jupiter": "गुरु",
    "Venus": "शुक्र",
    "Saturn": "शनि",
    "Rahu": "राहु",
    "Ketu": "केतु",
}

NAKSHATRA_LORDS = [
    "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn",
    "Mercury", "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter",
    "Saturn", "Mercury", "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu",
    "Jupiter", "Saturn", "Mercury",
]

# ── Yoga ─────────────────────────────────────────────────────────────────
YOGAS = [
    "Vishkambha",
    "Priti",
    "Ayushman",
    "Saubhagya",
    "Shobhana",
    "Atiganda",
    "Sukarma",
    "Dhriti",
    "Shula",
    "Ganda",
    "Vriddhi",
    "Dhruva",
    "Vyaghata",
    "Harshana",
    "Vajra",
    "Siddhi",
    "Vyatipata",
    "Variyana",
    "Parigha",
    "Shiva",
    "Siddha",
    "Sadhya",
    "Shubha",
    "Shukla",
    "Brahma",
    "Indra",
    "Vaidhriti",
]

YOGAS_HI = [
    "विष्कंभ", "प्रीति", "आयुष्मान", "सौभाग्य", "शोभन", "अतिगंड",
    "सुकर्मा", "धृति", "शूल", "गंड", "वृद्धि", "ध्रुव", "व्याघात",
    "हर्षण", "वज्र", "सिद्धि", "व्यतीपात", "वरीयान", "परिघ", "शिव",
    "सिद्ध", "साध्य", "शुभ", "शुक्ल", "ब्रह्म", "इंद्र", "वैधृति",
]

# Inauspicious Yogas are traditionally avoided for new work.
INAUSPICIOUS_YOGAS = {
    "Vishkambha", "Atiganda", "Shula", "Ganda", "Vyaghata", "Vajra",
    "Vyatipata", "Parigha", "Vaidhriti",
}

# ── Karana ───────────────────────────────────────────────────────────────
KARANA_MOVABLE = [
    "Bava",
    "Balava",
    "Kaulava",
    "Taitila",
    "Gara",
    "Vanija",
    "Vishti",
]
KARANA_MOVABLE_HI = [
    "बव", "बालव", "कौलव", "तैतिल", "गर", "वणिज", "विष्टि",
]
KARANA_FIXED = ["Kimstughna", "Shakuni", "Chatushpada", "Naga"]
KARANA_FIXED_HI = ["किंस्तुघ्न", "शकुनि", "चतुष्पद", "नाग"]

# ── Vara (weekday) ───────────────────────────────────────────────────────
VARA_NAMES = [
    "Raviwara",
    "Somawara",
    "Mangalawara",
    "Budhawara",
    "Guruwara",
    "Shukrawara",
    "Shaniwara",
]
VARA_NAMES_HI = [
    "रविवार",
    "सोमवार",
    "मंगलवार",
    "बुधवार",
    "गुरुवार",
    "शुक्रवार",
    "शनिवार",
]
WEEKDAY_NAMES = [
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]
WEEKDAY_NAMES_HI = [
    "रविवार",
    "सोमवार",
    "मंगलवार",
    "बुधवार",
    "गुरुवार",
    "शुक्रवार",
    "शनिवार",
]
WEEKDAY_LORDS = [
    "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn",
]
WEEKDAY_LORDS_HI = [
    "सूर्य", "चंद्र", "मंगल", "बुध", "गुरु", "शुक्र", "शनि",
]

# ── Rashi ────────────────────────────────────────────────────────────────
RASHIS = [
    "Mesha",
    "Vrishabha",
    "Mithuna",
    "Karka",
    "Simha",
    "Kanya",
    "Tula",
    "Vrishchika",
    "Dhanu",
    "Makara",
    "Kumbha",
    "Meena",
]
RASHIS_HI = [
    "मेष",
    "वृषभ",
    "मिथुन",
    "कर्क",
    "सिंह",
    "कन्या",
    "तुला",
    "वृश्चिक",
    "धनु",
    "मकर",
    "कुंभ",
    "मीन",
]
RASHIS_EN = [
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
]

# ── Hindu months and seasons ─────────────────────────────────────────────
HINDU_MONTHS = [
    "Chaitra",
    "Vaishakha",
    "Jyeshtha",
    "Ashadha",
    "Shravana",
    "Bhadrapada",
    "Ashwina",
    "Kartika",
    "Margashirsha",
    "Pausha",
    "Magha",
    "Phalguna",
]
HINDU_MONTHS_HI = [
    "चैत्र",
    "वैशाख",
    "ज्येष्ठ",
    "आषाढ़",
    "श्रावण",
    "भाद्रपद",
    "आश्विन",
    "कार्तिक",
    "मार्गशीर्ष",
    "पौष",
    "माघ",
    "फाल्गुन",
]

# Sun sign at the full moon that ends each lunar month.
MONTH_BY_PURNIMA_SUN_SIGN = [
    "Chaitra",
    "Vaishakha",
    "Jyeshtha",
    "Ashadha",
    "Shravana",
    "Bhadrapada",
    "Ashwina",
    "Kartika",
    "Margashirsha",
    "Pausha",
    "Magha",
    "Phalguna",
]

RITUS = [
    ("Vasanta", "वसंत", "Spring"),
    ("Grishma", "ग्रीष्म", "Summer"),
    ("Varsha", "वर्षा", "Monsoon"),
    ("Sharad", "शरद", "Autumn"),
    ("Hemanta", "हेमंत", "Pre-winter"),
    ("Shishira", "शिशिर", "Winter"),
]

AYANAS = {
    "UTTARAYANA": ("Uttarayana", "उत्तरायण"),
    "DAKSHINAYANA": ("Dakshinayana", "दक्षिणायन"),
}

# ── Choghadiya ───────────────────────────────────────────────────────────
# Fixed cycle followed by the day slots, starting at sunrise.
CHOGHADIYA_CYCLE = ["Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog"]

CHOGHADIYA_META = {
    "Amrit": ("अमृत", "Auspicious", "Moon", "Best for any auspicious work."),
    "Shubh": ("शुभ", "Auspicious", "Jupiter", "Ceremonies, worship and family events."),
    "Labh": ("लाभ", "Auspicious", "Mercury", "Business, trade and study."),
    "Char": ("चल", "Neutral", "Venus", "Travel and movement."),
    "Udveg": ("उद्वेग", "Inauspicious", "Sun", "Avoid new beginnings."),
    "Kaal": ("काल", "Inauspicious", "Saturn", "Avoid new beginnings."),
    "Rog": ("रोग", "Inauspicious", "Mars", "Avoid new beginnings and health risks."),
}

# The first day slot is ruled by the weekday lord. Index 0 = Sunday.
CHOGHADIYA_DAY_START = ["Udveg", "Amrit", "Rog", "Labh", "Shubh", "Char", "Kaal"]

# The night starts five weekdays ahead in the same cycle.
CHOGHADIYA_NIGHT_START = ["Shubh", "Char", "Kaal", "Udveg", "Amrit", "Rog", "Labh"]

# ── Muhurat tables ───────────────────────────────────────────────────────
# Rahu Kaal segment (1..8) of the daylight span, Sunday..Saturday.
RAHU_SEGMENT = [8, 2, 7, 5, 6, 4, 3]
# Yamaganda segment, Sunday..Saturday.
YAMAGANDA_SEGMENT = [5, 4, 3, 6, 7, 2, 1]
# Gulika segment, Sunday..Saturday.
GULIKA_SEGMENT = [7, 6, 5, 4, 3, 2, 1]

# Day muhurtas (1..15) that are Dur Muhurat, Sunday..Saturday.
DUR_MUHURTA_DAY = {
    0: [14],
    1: [9, 12],
    2: [4],
    3: [8],
    4: [6, 12],
    5: [4, 9],
    6: [1, 2],
}
# Tuesday also has a night Dur Muhurat (7th night muhurta).
DUR_MUHURTA_NIGHT = {2: [7]}

# Varjyam (Tyajya) start in ghatis from the Moon's entry into the nakshatra.
VARJYAM_GHATIKAS = [
    50, 24, 30, 40, 14, 21, 30, 20, 32,
    30, 20, 18, 21, 20, 14, 14, 10, 14,
    56, 24, 20, 10, 10, 18, 16, 24, 30,
]
# Amrita Kalam start in ghatis for the same nakshatra.
AMRIT_GHATIKAS = [
    42, 48, 54, 52, 38, 35, 54, 44, 56,
    54, 44, 42, 45, 44, 38, 38, 34, 38,
    44, 48, 44, 34, 34, 42, 40, 48, 54,
]

MOON_PHASES = [
    ("New Moon", "अमावस्या"),
    ("Waxing Crescent", "शुक्ल पक्ष बढ़ता चंद्रमा"),
    ("First Quarter", "शुक्ल अर्धचंद्र"),
    ("Waxing Gibbous", "बढ़ता चंद्रमा"),
    ("Full Moon", "पूर्णिमा"),
    ("Waning Gibbous", "घटता चंद्रमा"),
    ("Last Quarter", "कृष्ण अर्धचंद्र"),
    ("Waning Crescent", "कृष्ण पक्ष घटता चंद्रमा"),
]

# Sun ingress (sidereal sign) festivals.
SOLAR_SIGNS = {
    "Mesha Sankranti": 0,
    "Karka Sankranti": 3,
    "Tula Sankranti": 6,
    "Makar Sankranti": 9,
}
