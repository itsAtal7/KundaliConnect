"""Seed a starter set of consultation services for verified astrologers.

Idempotent: an astrologer who already has services is left untouched, so
admin or astrologer edits survive re-runs. Run ``seed_content`` first so the
consultation categories exist.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.astrologers.models import AstrologerProfile
from apps.consultations.models import ConsultationCategory, ConsultationService

CATEGORY_SLUG = "general-kundali-reading"
CAREER_SLUG = "career-profession"
MARRIAGE_SLUG = "marriage-relationships"

SERVICES = [
    (
        CATEGORY_SLUG,
        "Full kundali reading",
        "VIDEO",
        30,
        Decimal("499.00"),
        "A complete reading of your birth chart, current planetary periods and "
        "the questions you send before the consultation.",
    ),
    (
        CAREER_SLUG,
        "Career and profession consultation",
        "VIDEO",
        30,
        Decimal("599.00"),
        "Direction on work, professional growth and the timing of a change.",
    ),
    (
        MARRIAGE_SLUG,
        "Marriage and relationship consultation",
        "VIDEO",
        30,
        Decimal("699.00"),
        "Insight into partnership, compatibility and relationship timing.",
    ),
]


class Command(BaseCommand):
    help = "Create starter consultation services for verified astrologers."

    def handle(self, *args, **options):
        created = 0
        skipped = 0
        for profile in AstrologerProfile.objects.filter(
            verification_status=AstrologerProfile.Verification.VERIFIED,
            user__is_active=True,
        ):
            if ConsultationService.objects.filter(
                astrologer=profile, deleted_at__isnull=True
            ).exists():
                skipped += 1
                continue
            for category_slug, title, mode, minutes, price, description in SERVICES:
                category = ConsultationCategory.objects.filter(
                    slug=category_slug
                ).first()
                if category is None:
                    self.stderr.write(
                        "Missing consultation category "
                        f"'{category_slug}'. Run seed_content first."
                    )
                    continue
                ConsultationService.objects.create(
                    astrologer=profile,
                    category=category,
                    title=title,
                    mode=mode,
                    duration_minutes=minutes,
                    price=price,
                    description=description,
                    preparation_instructions=(
                        "Please keep your birth date, exact birth time and "
                        "birthplace ready, and note your main questions."
                    ),
                )
                created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created} consultation service(s); "
                f"skipped {skipped} astrologer(s) that already had services."
            )
        )
