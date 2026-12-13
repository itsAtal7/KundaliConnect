import os
import shutil
import struct
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.orders.models import Order, OrderItem, ProductReview

from .media import strip_jpeg_metadata
from .models import Category, Product, ProductImage

PASSWORD = "Saffron!2345"


def make_user(email, role=User.Role.CUSTOMER):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=email.split("@")[0].title(),
        role=role,
        is_email_verified=True,
    )


def png_bytes():
    signature = b"\x89PNG\r\n\x1a\n"
    text = b"\x00\x00\x00\x0dtEXtComment\x00hello"
    iend = b"\x00\x00\x00\x00IEND\xaeB`\x82"
    return signature + text + iend


class CatalogueApiTests(APITestCase):
    def setUp(self):
        self.rudraksha = Category.objects.create(
            name="Rudraksha", slug="rudraksha", sort_order=1
        )
        self.yantra = Category.objects.create(
            name="Yantra", slug="yantra", sort_order=2
        )
        Category.objects.create(
            name="Charms", slug="charms", parent=self.rudraksha, sort_order=1
        )

        self.mala = Product.objects.create(
            category=self.rudraksha,
            name="5 Mukhi Rudraksha Mala",
            slug="5-mukhi-rudraksha-mala",
            sku="RUD-5M-108",
            short_description="108-bead mala.",
            price="1499.00",
            discount_price="1299.00",
            stock_quantity=25,
            is_featured=True,
        )
        ProductImage.objects.create(
            product=self.mala,
            image_url="https://example.com/mala.jpg",
            alt_text="Five mukhi mala",
            is_primary=True,
        )
        self.yantra_product = Product.objects.create(
            category=self.yantra,
            name="Sri Yantra",
            slug="sri-yantra",
            sku="YAN-SRI",
            price="899.00",
            stock_quantity=0,
        )
        self.hidden = Product.objects.create(
            category=self.yantra,
            name="Hidden Product",
            slug="hidden-product",
            sku="HID-1",
            price="100.00",
            stock_quantity=5,
            is_active=False,
        )
        self.deleted = Product.objects.create(
            category=self.yantra,
            name="Deleted Product",
            slug="deleted-product",
            sku="DEL-1",
            price="100.00",
            stock_quantity=5,
            deleted_at=timezone.now(),
        )

    def test_list_is_enveloped_and_paginated(self):
        response = self.client.get("/api/v1/products/")
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert isinstance(body["data"], list)
        assert body["meta"]["total_items"] == 2
        assert body["meta"]["page"] == 1
        assert body["meta"]["page_size"] == 20

        slugs = {item["slug"] for item in body["data"]}
        assert slugs == {"5-mukhi-rudraksha-mala", "sri-yantra"}

    def test_money_is_rendered_as_decimal_strings_and_stock_status(self):
        response = self.client.get("/api/v1/products/")
        products = {item["slug"]: item for item in response.json()["data"]}
        mala = products["5-mukhi-rudraksha-mala"]
        assert mala["price"] == "1499.00"
        assert mala["discount_price"] == "1299.00"
        assert mala["effective_price"] == "1299.00"
        assert mala["stock_status"] == "in_stock"
        assert mala["primary_image"] == "https://example.com/mala.jpg"
        assert products["sri-yantra"]["stock_status"] == "out_of_stock"

    def test_category_filter_and_ordering(self):
        filtered = self.client.get("/api/v1/products/?category=yantra")
        assert filtered.json()["meta"]["total_items"] == 1

        ordered = self.client.get("/api/v1/products/?ordering=price")
        prices = [item["price"] for item in ordered.json()["data"]]
        assert prices == ["899.00", "1499.00"]

    def test_in_stock_and_search_filters(self):
        in_stock = self.client.get("/api/v1/products/?in_stock=true")
        assert in_stock.json()["meta"]["total_items"] == 1

        search = self.client.get("/api/v1/products/?q=mukhi")
        assert search.json()["meta"]["total_items"] == 1

        featured = self.client.get("/api/v1/products/?is_featured=true")
        assert featured.json()["meta"]["total_items"] == 1

    def test_detail_includes_images_and_related(self):
        response = self.client.get("/api/v1/products/5-mukhi-rudraksha-mala/")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["images"][0]["image_url"] == "https://example.com/mala.jpg"
        assert data["gst_rate"] == "5.00"
        assert data["related"] == []

    def test_inactive_and_deleted_products_are_hidden(self):
        assert self.client.get("/api/v1/products/hidden-product/").status_code == 404
        assert self.client.get("/api/v1/products/deleted-product/").status_code == 404

    def test_unknown_product_returns_enveloped_404(self):
        response = self.client.get("/api/v1/products/nope/")
        assert response.status_code == 404
        assert response.json()["code"] == "NOT_FOUND"

    def test_categories_tree_and_flat(self):
        flat = self.client.get("/api/v1/categories/")
        assert flat.json()["meta"]["total_items"] == 3

        tree = self.client.get("/api/v1/categories/?tree=true")
        roots = tree.json()["data"]
        assert [node["slug"] for node in roots] == ["rudraksha", "yantra"]
        assert roots[0]["children"][0]["slug"] == "charms"

    def test_anonymous_writes_are_rejected(self):
        response = self.client.post("/api/v1/products/", {}, format="json")
        assert response.status_code in {401, 403}
        assert response.json()["code"] in {"AUTH_REQUIRED", "PERMISSION_DENIED"}

    def test_staff_can_manage_categories_and_public_list_hides_inactive(self):
        astrologer = make_user("astro@example.com", role=User.Role.ASTROLOGER)
        self.client.force_authenticate(astrologer)
        created = self.client.post(
            "/api/v1/categories/",
            {"name": "Pooja Essentials", "description": "Items for daily worship."},
            format="json",
        )
        assert created.status_code == 201, created.json()
        slug = created.json()["data"]["slug"]

        hidden = self.client.delete(f"/api/v1/categories/{slug}/")
        assert hidden.status_code == 204
        managed = self.client.get("/api/v1/categories/?include_inactive=true")
        assert any(item["slug"] == slug and not item["is_active"] for item in managed.json()["data"])

        self.client.force_authenticate(None)
        public = self.client.get("/api/v1/categories/")
        assert all(item["slug"] != slug for item in public.json()["data"])


class ReviewModerationApiTests(APITestCase):
    def setUp(self):
        self.customer = make_user("asha@example.com")
        self.customer.full_name = "Asha Verma"
        self.customer.save(update_fields=["full_name"])
        self.other = make_user("bob@example.com")
        self.admin = make_user("admin@example.com", role=User.Role.SUPER_ADMIN)
        self.astrologer_user = make_user(
            "astrologer@example.com", role=User.Role.ASTROLOGER
        )
        self.astrologer = AstrologerProfile.objects.create(
            user=self.astrologer_user,
            display_name="Acharya Jyoti",
            slug="acharya-jyoti",
            verification_status=AstrologerProfile.Verification.VERIFIED,
        )
        self.category = Category.objects.create(name="Rudraksha", slug="rudraksha")
        self.product = Product.objects.create(
            category=self.category,
            name="5 Mukhi Rudraksha Mala",
            slug="5-mukhi-rudraksha-mala",
            sku="RUD-5M-108",
            price="1000.00",
            stock_quantity=10,
        )
        self.order = Order.objects.create(
            order_number="UJ-2026-900001",
            customer=self.customer,
            contact_email="asha@example.com",
            contact_phone="+919876543210",
            status=Order.Status.DELIVERED,
            payment_status=Order.PaymentStatus.PAID,
            subtotal="1000.00",
            platform_fee_total="100.00",
            grand_total="1100.00",
            shipping_address_snapshot={"recipient_name": "Asha"},
            placed_at=timezone.now(),
        )
        self.item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.product.sku,
            product_slug_snapshot=self.product.slug,
            unit_price_snapshot="1000.00",
            quantity=1,
            line_total="1000.00",
            platform_fee_snapshot="100.00",
        )

    def _submit(self, rating=5):
        return self.client.post(
            f"/api/v1/products/{self.product.slug}/reviews/",
            {
                "order_item_id": str(self.item.id),
                "rating": rating,
                "title": "Beautiful mala",
                "body": "The beads feel authentic and the packaging was careful.",
            },
            format="json",
        )

    def test_review_is_pending_until_moderated(self):
        self.client.force_authenticate(self.customer)
        response = self._submit()
        assert response.status_code == 201, response.json()
        assert response.json()["data"]["status"] == "PENDING"

        public = self.client.get(f"/api/v1/products/{self.product.slug}/reviews/")
        assert public.json()["data"]["results"] == []
        assert public.json()["data"]["summary"]["rating_count"] == 0

        self.client.force_authenticate(self.admin)
        review_id = response.json()["data"]["id"]
        moderated = self.client.post(
            f"/api/v1/admin/reviews/{review_id}/moderate/",
            {"status": "APPROVED"},
            format="json",
        )
        assert moderated.status_code == 200, moderated.json()

        self.product.refresh_from_db()
        assert str(self.product.rating_avg) == "5.00"
        assert self.product.rating_count == 1

        public = self.client.get(f"/api/v1/products/{self.product.slug}/reviews/")
        data = public.json()["data"]
        assert len(data["results"]) == 1
        assert data["results"][0]["rating"] == 5
        assert data["results"][0]["reviewer_name"] == "Asha V."
        assert "verma" not in data["results"][0]["reviewer_name"].lower()
        assert data["summary"]["breakdown"]["5"] == 1

    def test_review_requires_delivered_order_and_one_per_item(self):
        self.order.status = Order.Status.SHIPPED
        self.order.save(update_fields=["status"])
        self.client.force_authenticate(self.customer)
        blocked = self._submit()
        assert blocked.status_code == 409
        assert blocked.json()["code"] == "REVIEW_NOT_ALLOWED"

        self.order.status = Order.Status.DELIVERED
        self.order.save(update_fields=["status"])
        assert self._submit().status_code == 201
        duplicate = self._submit(rating=4)
        assert duplicate.status_code == 409
        assert duplicate.json()["code"] == "REVIEW_EXISTS"

    def test_customer_can_review_product_without_purchase_and_astrologer_moderates(self):
        self.client.force_authenticate(self.customer)
        submitted = self.client.post(
            f"/api/v1/products/{self.product.slug}/reviews/",
            {
                "rating": 4,
                "title": "Good quality",
                "body": "The product arrived as described.",
            },
            format="json",
        )
        assert submitted.status_code == 201, submitted.json()
        review_id = submitted.json()["data"]["id"]
        public = self.client.get(f"/api/v1/products/{self.product.slug}/reviews/")
        assert public.json()["data"]["results"] == []

        duplicate = self.client.post(
            f"/api/v1/products/{self.product.slug}/reviews/",
            {"rating": 5, "body": "Another review."},
            format="json",
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["code"] == "REVIEW_EXISTS"

        self.client.force_authenticate(self.astrologer_user)
        moderated = self.client.post(
            f"/api/v1/admin/reviews/{review_id}/moderate/",
            {"status": "APPROVED"},
            format="json",
        )
        assert moderated.status_code == 200, moderated.json()
        public = self.client.get(f"/api/v1/products/{self.product.slug}/reviews/")
        assert public.json()["data"]["results"][0]["verified_purchase"] is False

    def test_astrologer_reviews_are_hidden_until_approved(self):
        url = f"/api/v1/astrologers/{self.astrologer.slug}/reviews/"
        self.client.force_authenticate(self.customer)
        submitted = self.client.post(
            url,
            {
                "rating": 5,
                "title": "Very helpful",
                "body": "Clear and thoughtful guidance.",
            },
            format="json",
        )
        assert submitted.status_code == 201, submitted.json()
        review_id = submitted.json()["data"]["id"]
        own = self.client.get(url).json()["data"]
        assert own["results"] == []
        assert own["my_review"]["rating"] == 5
        assert own["my_review"]["status"] == "PENDING"

        self.client.force_authenticate(self.astrologer_user)
        moderated = self.client.post(
            f"/api/v1/astrologer/reviews/{review_id}/moderate/",
            {"status": "APPROVED"},
            format="json",
        )
        assert moderated.status_code == 200, moderated.json()
        self.astrologer.refresh_from_db()
        assert str(self.astrologer.rating_avg) == "5.00"
        assert self.astrologer.rating_count == 1

        self.client.force_authenticate(None)
        public = self.client.get(url).json()["data"]
        assert len(public["results"]) == 1
        assert public["my_review"] is None
        assert public["summary"]["rating_count"] == 1

    def test_review_rejects_another_customers_order_item(self):
        self.client.force_authenticate(self.other)
        response = self._submit()
        assert response.status_code == 404

    def test_customer_cannot_moderate_reviews(self):
        self.client.force_authenticate(self.customer)
        self._submit()
        review = ProductReview.objects.get()
        response = self.client.post(
            f"/api/v1/admin/reviews/{review.id}/moderate/",
            {"status": "APPROVED"},
            format="json",
        )
        assert response.status_code == 403

    def test_rejected_review_is_not_published(self):
        self.client.force_authenticate(self.customer)
        review_id = self._submit().json()["data"]["id"]
        self.client.force_authenticate(self.admin)
        self.client.post(
            f"/api/v1/admin/reviews/{review_id}/moderate/",
            {"status": "REJECTED", "note": "Contains a phone number."},
            format="json",
        )
        self.product.refresh_from_db()
        assert self.product.rating_count == 0
        assert self.product.rating_avg is None


class ProductImageUploadTests(APITestCase):
    def setUp(self):
        self.admin = make_user("admin@example.com", role=User.Role.SUPER_ADMIN)
        self.category = Category.objects.create(name="Rudraksha", slug="rudraksha")
        self.product = Product.objects.create(
            category=self.category,
            name="5 Mukhi Rudraksha Mala",
            slug="5-mukhi-rudraksha-mala",
            sku="RUD-5M-108",
            price="1000.00",
            stock_quantity=10,
        )
        self.media_root = tempfile.mkdtemp()
        self.client.force_authenticate(self.admin)

    def tearDown(self):
        shutil.rmtree(self.media_root, ignore_errors=True)

    def _upload(self, name, content, content_type, **extra):
        upload = SimpleUploadedFile(name, content, content_type=content_type)
        return self.client.post(
            f"/api/v1/products/{self.product.slug}/images/",
            {"image": upload, "is_primary": True, **extra},
            format="multipart",
        )

    def test_png_upload_is_stored_and_served(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self._upload("mala.png", png_bytes(), "image/png")
            assert response.status_code == 201, response.json()
            data = response.json()["data"]
            assert data["image_url"].startswith("/media/products/")
            assert data["image_url"].endswith(".png")
            stored = data["image_url"].split("/media/", 1)[1]
            assert os.path.exists(os.path.join(self.media_root, stored))
        image = ProductImage.objects.get(product=self.product)
        assert image.is_primary is True

    def test_delete_removes_the_stored_file(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self._upload("mala.png", png_bytes(), "image/png")
            data = response.json()["data"]
            stored = data["image_url"].split("/media/", 1)[1]
            path = os.path.join(self.media_root, stored)
            assert os.path.exists(path)

            removed = self.client.delete(
                f"/api/v1/products/{self.product.slug}/images/{data['id']}/"
            )
            assert removed.status_code == 204
            assert not os.path.exists(path)
        assert ProductImage.objects.count() == 0

    def test_non_image_content_is_rejected(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self._upload("note.png", b"not an image", "image/png")
        assert response.status_code == 400
        assert response.json()["code"] == "VALIDATION_ERROR"
        assert ProductImage.objects.count() == 0

    def test_content_type_must_match_the_bytes(self):
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self._upload("mala.png", png_bytes(), "image/jpeg")
        assert response.status_code == 400

    def test_oversized_image_is_rejected(self):
        with self.settings(MEDIA_ROOT=self.media_root, PRODUCT_IMAGE_MAX_BYTES=4):
            response = self._upload("mala.png", png_bytes(), "image/png")
        assert response.status_code == 422
        assert response.json()["code"] == "FILE_TOO_LARGE"

    def test_customer_cannot_upload_product_images(self):
        customer = make_user("asha@example.com")
        self.client.force_authenticate(customer)
        with self.settings(MEDIA_ROOT=self.media_root):
            response = self._upload("mala.png", png_bytes(), "image/png")
        assert response.status_code == 403


class ImageSanitizerTests(TestCase):
    def test_jpeg_exif_segment_is_removed(self):
        payload = b"Exif\x00\x00" + b"0" * 20
        app1 = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
        data = b"\xff\xd8" + app1 + b"\xff\xda\x00\x01"
        cleaned = strip_jpeg_metadata(data)
        assert b"Exif\x00\x00" not in cleaned
        assert cleaned.startswith(b"\xff\xd8")
        assert cleaned.endswith(b"\xff\xda\x00\x01")


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent(self):
        call_command("seed_catalogue", verbosity=0)
        call_command("seed_catalogue", verbosity=0)
        assert Category.objects.count() == 7
        assert Product.objects.count() == 8
        assert Category.objects.filter(is_ujjain_special=True).count() == 1
