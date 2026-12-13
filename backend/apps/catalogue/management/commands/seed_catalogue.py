from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.catalogue.models import Category, Product

CATEGORIES = [
    "Charms & Spiritual Accessories",
    "Rudraksha",
    "Yantra",
    "Pooja Essentials",
    "Ujjain Spiritual Products",
    "Gifts",
    "Other Sacred Items",
]

PRODUCTS = [
    {
        "name": "5 Mukhi Rudraksha Mala",
        "category": "Rudraksha",
        "sku": "RUD-5M-108",
        "short_description": "108-bead five-mukhi Rudraksha mala.",
        "price": "1499.00",
        "discount_price": "1299.00",
        "stock_quantity": 25,
        "is_featured": True,
        "traditional_significance": "Traditionally worn for calm and focus during japa.",
    },
    {
        "name": "Sri Yantra Brass Plate",
        "category": "Yantra",
        "sku": "YAN-SRI-BR",
        "short_description": "Hand-etched brass Sri Yantra for puja placement.",
        "price": "899.00",
        "stock_quantity": 12,
        "is_featured": True,
        "traditional_significance": "A traditional geometric focus for daily worship.",
    },
    {
        "name": "Ujjain Mahakal Temple Prasad Pack",
        "category": "Ujjain Spiritual Products",
        "sku": "UJN-PRSAD-01",
        "short_description": "Prasad and rudraksha from the Ujjain tradition.",
        "price": "349.00",
        "stock_quantity": 40,
        "is_ujjain_special": True,
        "is_featured": True,
    },
    {
        "name": "Brass Diya Pair",
        "category": "Pooja Essentials",
        "sku": "POO-DIYA-02",
        "short_description": "Two solid brass diyas for daily aarti.",
        "price": "499.00",
        "stock_quantity": 30,
    },
    {
        "name": "Om Namah Shivaya Copper Bracelet",
        "category": "Charms & Spiritual Accessories",
        "sku": "CHM-OM-BR",
        "short_description": "Copper bracelet with an engraved mantra.",
        "price": "399.00",
        "stock_quantity": 0,
    },
    {
        "name": "Sphatik Mala",
        "category": "Rudraksha",
        "sku": "RUD-SPH-108",
        "short_description": "108-bead clear quartz mala for japa.",
        "price": "1899.00",
        "stock_quantity": 8,
        "is_featured": True,
    },
    {
        "name": "Gomti Chakra Set",
        "category": "Ujjain Spiritual Products",
        "sku": "UJN-GOM-09",
        "short_description": "Set of nine natural Gomti chakras.",
        "price": "299.00",
        "stock_quantity": 50,
        "is_ujjain_special": True,
    },
    {
        "name": "Pooja Samagri Gift Box",
        "category": "Gifts",
        "sku": "GFT-SAMAGRI-01",
        "short_description": "Assorted samagri in a reusable gift box.",
        "price": "1199.00",
        "discount_price": "999.00",
        "stock_quantity": 15,
    },
]


class Command(BaseCommand):
    help = "Seed product categories and sample products (idempotent)."

    def handle(self, *args, **options):
        categories = {}
        for index, name in enumerate(CATEGORIES):
            category, _ = Category.objects.update_or_create(
                slug=slugify(name),
                defaults={
                    "name": name,
                    "sort_order": index,
                    "is_active": True,
                    "is_ujjain_special": name == "Ujjain Spiritual Products",
                },
            )
            categories[name] = category

        created = 0
        for entry in PRODUCTS:
            data = dict(entry)
            category_name = data.pop("category")
            product, _ = Product.objects.update_or_create(
                sku=data.pop("sku"),
                defaults={
                    "category": categories[category_name],
                    "slug": slugify(data["name"]),
                    **data,
                },
            )
            created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(categories)} categories and {created} products."
            )
        )
