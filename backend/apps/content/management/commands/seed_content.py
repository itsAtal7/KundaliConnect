"""Seed Phase 2 content: consultation categories, policy drafts, FAQs, settings.

Idempotent: existing rows are never overwritten, so admin edits survive re-runs.
Legal copy ships as drafts with ``reviewed_by_legal=False`` (BR-097).
"""
from datetime import date

from django.core.management.base import BaseCommand

from apps.content.models import BlogPost, FAQ, LegalPage, PlatformSetting

CONSULTATION_CATEGORIES = [
    (
        "General Kundali Reading",
        "general-kundali-reading",
        "A full reading of the birth chart, its strengths and current themes.",
        1,
    ),
    (
        "Career & Profession",
        "career-profession",
        "Direction on work, professional growth and timing of changes.",
        2,
    ),
    (
        "Marriage & Relationships",
        "marriage-relationships",
        "Insight into partnerships, compatibility and relationship timing.",
        3,
    ),
    (
        "Education",
        "education",
        "Guidance on study choices, examinations and learning directions.",
        4,
    ),
    (
        "Finance & Business",
        "finance-business",
        "Reflection on financial patterns and business decisions.",
        5,
    ),
    (
        "Dosha / Planetary Analysis",
        "dosha-planetary-analysis",
        "Analysis of planetary placements and traditional remedial measures.",
        6,
    ),
]

POLICIES = [
    (
        "privacy-policy",
        "Privacy Policy",
        "How we collect, use, protect and retain your information.",
        """## Information we collect
We collect the details you give us when you create an account, book a consultation or pooja, place an order, or contact support: your name, email address, phone number, delivery addresses and the details of your bookings.

## Kundali details and consultation questions
Birth details and the questions you submit for a consultation are sensitive. They are encrypted at rest, never included in list views, logs or analytics, and are shown only to you and the astrologer assigned to that booking. Platform administrators may access them only through an audited action.

## How we use your information
We use your information to provide the services you request, process payments, deliver orders, send transactional notifications, prevent fraud and meet legal obligations. We do not sell your personal information.

## Retention
Financial records are kept for the statutory period. Kundali data and chat records are retained for up to three years after last activity unless a longer period is required by law. You may request deletion of personal data that we are not legally required to retain.

## Contact
Questions about this policy can be sent to the support address shown on the Contact page.""",
        1,
    ),
    (
        "terms",
        "Terms of Service",
        "The terms that apply when you use this platform.",
        """## Using this platform
You must provide accurate information, keep your account credentials secure and use the platform lawfully. You are responsible for activity under your account.

## Services
Consultations, pooja services and products are offered by independent astrologers and practitioners through this platform. The platform facilitates discovery, booking and payment; it does not itself perform consultations or rituals.

## Payments
Prices are shown in Indian Rupees. The astrologer's price and the platform fee are displayed as separate lines before payment. Payments are processed by our payment gateway; we do not store card numbers, UPI PINs or bank credentials.

## Acceptable use
Do not misuse the platform, attempt to access other users' records, scrape content, or submit false bookings or reviews.

## Changes
We may update these terms. Material changes will be reflected in the version and effective date on this page.""",
        2,
    ),
    (
        "shipping-policy",
        "Shipping Policy",
        "Delivery timelines, charges and serviceability for physical products.",
        """## Where we ship
Physical products are shipped within India only. Delivery is from our Ujjain warehouse to the address you provide at checkout.

## Charges and timelines
A flat shipping charge applies to orders below the free-shipping threshold shown at checkout. Estimated delivery is calculated in business days and excludes Sundays and public holidays. Remote pincodes may take longer.

## Tracking
Once an order is dispatched you will receive the carrier name, tracking number and tracking link. You can also view this in your account.

## Delays
Weather, festival seasons, carrier disruptions and local restrictions can delay delivery. We will share updates where the carrier provides them.""",
        3,
    ),
    (
        "cancellation-refund",
        "Cancellation & Refund Policy",
        "How cancellations, returns and refunds work.",
        """## Product orders
Orders can be cancelled for a full refund while they are pending payment, confirmed or processing, within 24 hours of placement. Once an order is packed it moves to the return process instead.

## Returns
Unused, sealed products may be returned within 7 days of delivery. Hygiene-sensitive items are excluded and are labelled on the product page. Refunds are processed after inspection. Shipping charges are refunded only for damaged or incorrect items.

## Consultations
A consultation may be cancelled for a full refund up to 24 hours before the scheduled start. Inside that window, cancellation is at the platform's discretion. If an astrologer cancels, you receive a full refund and priority rebooking.

## Pooja bookings
A pooja booking may be cancelled for a full refund before the date is confirmed and the ritual begins. Once the ritual has been performed, the proof of performance is the record and refunds are at the platform's discretion.

## Refund timing
Approved refunds are sent back to the original payment method. Gateway processing times vary, typically 5–7 business days.""",
        4,
    ),
    (
        "consultation-policy",
        "Consultation Policy",
        "What to expect from a kundali consultation.",
        """## Before your consultation
Please provide accurate birth details. If your birth time is unknown, mark it as unknown so the astrologer can prepare accordingly. Prepare your specific questions in advance.

## During your consultation
Video and phone consultations run for the duration shown on the service you booked. Written-report consultations are delivered as a document through your account. Please join on time; a no-show may not be refundable.

## Rescheduling
You may reschedule up to 24 hours before the start time, subject to availability and a limit of two reschedules per booking.

## Confidentiality
Your birth details and questions are visible only to you and the astrologer assigned to your booking, unless you share them yourself.

## Scope
Consultations offer guidance and reflection. They are not medical, legal, financial or psychological advice, and outcomes cannot be guaranteed.""",
        5,
    ),
    (
        "disclaimer",
        "Disclaimer",
        "Important limits on astrology and spiritual services.",
        """Astrology consultations, remedies, pooja and anushthan services offered through this platform are traditional spiritual and religious practices. They are intended for guidance, reflection and devotional purposes only.

They are not a substitute for professional medical, legal, financial or psychological advice. Please consult a qualified professional for such matters. Do not delay or discontinue professional treatment because of anything discussed in a consultation or described on this site.

No outcome, result, cure or guarantee is promised or implied. Pooja and anushthan are performed as traditional practices; their performance is documented, but results are not guaranteed.

Product descriptions describe traditional significance and usage. They are not health claims.

By booking or purchasing, you confirm that you understand and accept this disclaimer.""",
        6,
    ),
]

FAQS = [
    # Consultation
    (
        "CONSULTATION",
        "How do I book a consultation?",
        "Choose a consultation category on this site, pick an astrologer and a service, select an available time, then share your birth details and questions. The slot is held for a short window while you complete payment, after which your booking is confirmed.",
        1,
    ),
    (
        "CONSULTATION",
        "Is my birth time required?",
        "Birth time is required unless you tick \u201cbirth time unknown\u201d. If it is unknown, your astrologer will see the flag and prepare the reading accordingly.",
        2,
    ),
    (
        "CONSULTATION",
        "Who can see my birth details and questions?",
        "Only you and the astrologer assigned to that booking. The data is encrypted at rest and is never shown in lists, logs or notifications.",
        3,
    ),
    (
        "CONSULTATION",
        "Can I reschedule or cancel?",
        "You can cancel for a full refund up to 24 hours before the consultation starts. Rescheduling is available up to 24 hours before the start, subject to availability.",
        4,
    ),
    # Pooja
    (
        "POOJA",
        "Where are poojas performed?",
        "Pooja and anushthan services are performed at the location described on each service page, typically in Ujjain. The listing states where the ritual takes place and how long it lasts.",
        1,
    ),
    (
        "POOJA",
        "Will I receive proof of the pooja?",
        "Yes, where the service includes it. After the ritual, the team publishes photos, video or notes to your booking timeline, visible only to you.",
        2,
    ),
    (
        "POOJA",
        "Is a particular outcome guaranteed?",
        "No. Pooja and anushthan are traditional spiritual practices. They are performed with care, but no result, cure or outcome is promised or guaranteed.",
        3,
    ),
    (
        "POOJA",
        "How is the date confirmed?",
        "The date you request is a preference. The team confirms the actual date after checking the muhurat and practitioner availability, and your booking timeline shows the confirmed date.",
        4,
    ),
    # Products
    (
        "PRODUCTS",
        "Do you ship across India?",
        "Yes, physical products are shipped within India. A flat shipping charge applies below the free-shipping threshold, and you will receive tracking details after dispatch.",
        1,
    ),
    (
        "PRODUCTS",
        "How are products described?",
        "Each listing gives the material, size, weight, usage instructions and traditional significance. We do not make health or outcome claims.",
        2,
    ),
    (
        "PRODUCTS",
        "Can I return a product?",
        "Unused, sealed products can be returned within 7 days of delivery. Hygiene-sensitive items are excluded and labelled on the product page.",
        3,
    ),
    (
        "PRODUCTS",
        "Can I review a product?",
        "Logged-in customers can review products and astrologers. Reviews are moderated before publication, and ratings are never invented.",
        4,
    ),
    # General
    (
        "GENERAL",
        "Which payment methods are accepted?",
        "Payments are processed by Razorpay and support UPI, cards, net banking and wallets. The platform never stores your card or UPI credentials.",
        1,
    ),
    (
        "GENERAL",
        "How do I contact support?",
        "Use the Contact page to send a message, or reach us on the WhatsApp number shown in the footer. We reply during business hours.",
        2,
    ),
    (
        "GENERAL",
        "Is my personal data private?",
        "Yes. We use your data to provide the services you request and do not sell it. Sensitive booking details are encrypted and access is limited.",
        3,
    ),
    (
        "GENERAL",
        "Can I browse without an account?",
        "Yes. You can browse the site, astrologers, services and products without an account. An account is needed to book, pay or view your bookings.",
        4,
    ),
]


BLOG_DRAFTS = [
    (
        "ASTROLOGY",
        "How to read your birth chart: a beginner's guide",
        "how-to-read-your-birth-chart",
        "The houses, signs and planets in a kundali, and what each part describes.",
        """## Start with the lagna
A birth chart is read from the ascendant, or lagna. It sets the frame for the houses that follow.

## The twelve houses
Each house describes an area of life: body and self, family, siblings, home, children, health, partnership, inheritance, fortune, work, gains and loss. The sign on a house and the planets in it shape how that area shows up.

## Planets as significators
The Sun, Moon, Mars, Mercury, Jupiter, Venus and Saturn each carry a natural theme. Their house, sign and aspects show where that theme is strong or under stress.

## Dashas give timing
A chart shows promise; a dasha period shows when that promise can express. Read the chart and the current period together.""",
        "Ujjain Editorial",
    ),
    (
        "UJJAIN",
        "Why Ujjain is a centre of Jyotish practice",
        "why-ujjain-is-a-centre-of-jyotish",
        "The city of Mahakal has a long association with astronomy, timekeeping and astrology.",
        """## A city of timekeepers
Ujjain sits on the Tropic of Cancer and was long used as a reference point for Indian astronomy. The observatory of Jantar Mantar, built in the eighteenth century, still stands near the river.

## Mahakal and the sacred geography
Pilgrims come to the Mahakaleshwar temple and to the ghats of the Shipra. This devotional life is the setting in which local astrologers and purohits work.

## A living tradition
Jyotish in Ujjain is not a museum piece. Practitioners read charts, time ceremonies and guide families through samskaras, as they have for generations.""",
        "Ujjain Editorial",
    ),
    (
        "POOJA",
        "Choosing an anushthan: what a muhurat actually fixes",
        "choosing-an-anushthan-muhurat",
        "A muhurat selects a time window. It does not promise an outcome.",
        """## What the muhurat does
A muhurat is a chosen time window for a ritual, based on the panchang. It aligns the ceremony with traditional timing rules.

## What it does not do
A muhurat does not guarantee a result. Pooja and anushthan are devotional practices carried out with care; the platform makes no promise of an outcome.

## Before you book
Read the service page for where and how the ritual is performed, what proof is shared, and how dates are confirmed. Ask questions before payment if anything is unclear.""",
        "Ujjain Editorial",
    ),
    (
        "PRODUCTS",
        "Caring for rudraksha and other sacred items",
        "caring-for-rudraksha-and-sacred-items",
        "Simple, traditional ways to keep sacred objects clean and respected.",
        """## Clean gently
Use a soft cloth and clean water. Avoid harsh soaps, chemicals and long soaking, which can damage the surface.

## Store with care
Keep items in a clean, dry place. A cloth pouch protects them from dust and scratches.

## Respect the tradition
Traditional practice treats these objects with respect. Follow the usage notes on the product page, and use your own judgement about what fits your practice.""",
        "Ujjain Editorial",
    ),
]


class Command(BaseCommand):
    help = "Seed consultation categories, policy drafts, FAQs and platform settings."

    def handle(self, *args, **options):
        from apps.consultations.models import ConsultationCategory

        for name, slug, description, order in CONSULTATION_CATEGORIES:
            ConsultationCategory.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "short_description": description[:300],
                    "description": description,
                    "sort_order": order,
                },
            )

        for slug, title, summary, content, order in POLICIES:
            LegalPage.objects.get_or_create(
                slug=slug,
                defaults={
                    "title": title,
                    "content": f"# {title}\n\n{summary}\n\n{content}",
                    "version": "1.0",
                    "effective_date": date.today(),
                    "reviewed_by_legal": False,
                    "is_published": True,
                    "sort_order": order,
                },
            )

        for group, question, answer, order in FAQS:
            FAQ.objects.get_or_create(
                question=question,
                defaults={"group": group, "answer": answer, "sort_order": order},
            )

        for category, title, slug, excerpt, content, author in BLOG_DRAFTS:
            BlogPost.objects.get_or_create(
                slug=slug,
                defaults={
                    "category": category,
                    "title": title,
                    "excerpt": excerpt,
                    "content": f"# {title}\n\n{content}",
                    "author_name": author,
                    "is_published": False,
                },
            )

        PlatformSetting.load()

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded consultation categories, policy drafts, FAQs, blog drafts and settings."
            )
        )
