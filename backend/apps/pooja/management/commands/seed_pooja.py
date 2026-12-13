"""Seed pooja categories and services (idempotent).

Copy follows BR-098: traditional practice wording only, no guaranteed outcomes.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.pooja.models import PoojaCategory, PoojaService

DISCLAIMER = (
    "Pooja and Anushthan are traditional spiritual practices. They are not medical "
    "treatment and do not guarantee any outcome."
)

CATEGORIES = [
    ("Graha Shanti", "graha-shanti", "Traditional shanti practices for planetary peace.", 1),
    ("Navagraha Pooja", "navagraha-pooja", "Offerings to the nine planetary deities.", 2),
    ("Mahamrityunjaya Jaap", "mahamrityunjaya-jaap", "Traditional Rudra mantra recitation.", 3),
    ("Rudrabhishek", "rudrabhishek", "Abhishek of the Shiv lingam with traditional offerings.", 4),
    ("Shiv Pooja", "shiv-pooja", "Daily and special Shiv worship in Ujjain.", 5),
    ("Mangal Remedies", "mangal-remedies", "Traditional practices associated with Mangal.", 6),
    ("Rahu/Ketu Remedies", "rahu-ketu-remedies", "Traditional practices associated with Rahu and Ketu.", 7),
    ("Personalised Anushthan", "personalised-anushthan", "Custom anushthan arranged with guidance.", 8),
]

SERVICES = [
    {
        "category": "graha-shanti",
        "name": "Graha Shanti Pooja",
        "what_it_is": "A traditional shanti pooja arranged with a practising pandit in Ujjain.",
        "traditional_significance": "Traditionally performed for planetary peace and a settled mind.",
        "suitable_for": "Seekers who wish to observe a traditional shanti practice with guidance.",
        "inclusions": ["Pandit coordination", "Samagri arrangement", "Sankalp with your name and gotra"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 2 hours",
        "price": "2100.00",
        "what_customer_receives": "Photos of the pooja and a short summary of the ritual performed.",
        "proof_policy": "Photos are published to your booking timeline after the pooja; download links are private to you.",
        "is_ujjain_special": True,
        "sort_order": 1,
    },
    {
        "category": "navagraha-pooja",
        "name": "Navagraha Shanti Pooja",
        "what_it_is": "A traditional pooja honouring the nine grahas, arranged on your behalf.",
        "traditional_significance": "Traditionally observed for harmony among the nine planetary influences.",
        "suitable_for": "Devotees seeking a structured Navagraha observance.",
        "inclusions": ["Pandit coordination", "Navagraha samagri", "Sankalp with your name and gotra"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 2–3 hours",
        "price": "3100.00",
        "what_customer_receives": "Photos of the pooja and a short summary of the ritual performed.",
        "proof_policy": "Photos are published to your booking timeline after the pooja.",
        "sort_order": 2,
    },
    {
        "category": "mahamrityunjaya-jaap",
        "name": "Mahamrityunjaya Jaap",
        "what_it_is": "Traditional recitation of the Mahamrityunjaya mantra by a pandit on your behalf.",
        "traditional_significance": "Traditionally practised for inner strength and peace of mind.",
        "suitable_for": "Seekers who wish to observe this traditional jaap with a sankalp.",
        "inclusions": ["Pandit coordination", "Jaap with sankalp", "Offering at the temple"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "1 day, jaap duration confirmed on booking",
        "price": "5100.00",
        "what_customer_receives": "Photos from the jaap and a short summary of the practice performed.",
        "proof_policy": "Proof is published to your booking timeline after completion.",
        "sort_order": 3,
    },
    {
        "category": "rudrabhishek",
        "name": "Rudrabhishek",
        "what_it_is": "Abhishek of the Shiv lingam with milk, water and traditional offerings.",
        "traditional_significance": "Traditionally performed as an expression of devotion to Shiv.",
        "suitable_for": "Devotees who wish to sponsor a Rudrabhishek.",
        "inclusions": ["Pandit coordination", "Abhishek samagri", "Sankalp with your name and gotra"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 1–2 hours",
        "price": "2600.00",
        "what_customer_receives": "Photos of the abhishek and a short summary of the ritual performed.",
        "proof_policy": "Photos are published to your booking timeline after the pooja.",
        "is_ujjain_special": True,
        "sort_order": 4,
    },
    {
        "category": "shiv-pooja",
        "name": "Shiv Pooja",
        "what_it_is": "A traditional Shiv pooja arranged at a Ujjain temple.",
        "traditional_significance": "Traditionally offered as a simple act of devotion.",
        "suitable_for": "Devotees seeking a straightforward Shiv pooja.",
        "inclusions": ["Pandit coordination", "Pooja samagri", "Sankalp"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 1 hour",
        "price": "1100.00",
        "what_customer_receives": "Photos of the pooja and a short summary.",
        "proof_policy": "Photos are published to your booking timeline after the pooja.",
        "sort_order": 5,
    },
    {
        "category": "mangal-remedies",
        "name": "Mangal Shanti Anushthan",
        "what_it_is": "A traditional anushthan associated with Mangal, arranged with a pandit.",
        "traditional_significance": "Traditionally practised for harmony in family and relationships.",
        "suitable_for": "Seekers who wish to observe a traditional Mangal practice.",
        "inclusions": ["Pandit coordination", "Samagri", "Sankalp with your name and gotra"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 2 hours",
        "price": "2100.00",
        "what_customer_receives": "Photos of the anushthan and a short summary.",
        "proof_policy": "Proof is published to your booking timeline after completion.",
        "sort_order": 6,
    },
    {
        "category": "rahu-ketu-remedies",
        "name": "Rahu-Ketu Shanti",
        "what_it_is": "A traditional shanti practice associated with Rahu and Ketu.",
        "traditional_significance": "Traditionally observed for steadiness during planetary periods.",
        "suitable_for": "Seekers who wish to observe a traditional Rahu-Ketu practice.",
        "inclusions": ["Pandit coordination", "Samagri", "Sankalp"],
        "performed_at": "Ujjain temples, subject to availability",
        "duration_text": "About 2 hours",
        "price": "2100.00",
        "what_customer_receives": "Photos of the shanti and a short summary.",
        "proof_policy": "Proof is published to your booking timeline after completion.",
        "sort_order": 7,
    },
    {
        "category": "personalised-anushthan",
        "name": "Personalised Anushthan",
        "what_it_is": "A custom anushthan discussed with our team and arranged with a pandit.",
        "traditional_significance": "Traditionally shaped around the devotee's stated intention.",
        "suitable_for": "Devotees with a specific traditional practice in mind.",
        "inclusions": ["Team consultation", "Pandit coordination", "Samagri", "Sankalp"],
        "performed_at": "Ujjain, location confirmed after discussion",
        "duration_text": "Confirmed after discussion",
        "price": "5100.00",
        "what_customer_receives": "Photos and a written summary of the practice performed.",
        "proof_policy": "Scope, date and proof format are confirmed with you before scheduling.",
        "sort_order": 8,
    },
]


class Command(BaseCommand):
    help = "Seed pooja categories and services idempotently."

    def handle(self, *args, **options):
        created_categories = 0
        categories = {}
        for name, slug, description, sort_order in CATEGORIES:
            category, created = PoojaCategory.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": description,
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
            categories[slug] = category
            created_categories += int(created)

        created_services = 0
        for item in SERVICES:
            data = dict(item)
            category = categories[data.pop("category")]
            data.setdefault("disclaimer", DISCLAIMER)
            _, created = PoojaService.objects.get_or_create(
                slug=data["name"].lower().replace(" ", "-").replace("/", "-"),
                defaults={**data, "category": category, "is_active": True},
            )
            created_services += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Pooja seed: {created_categories} categories, {created_services} services created "
                f"(total {PoojaCategory.objects.count()}/{PoojaService.objects.count()}) "
                f"at {timezone.now().isoformat()}"
            )
        )
