from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.consultations.models import ConsultationCategory

from apps.accounts.models import User
from apps.audit.models import AuditLog

from .models import BlogPost, ContactEnquiry, FAQ, LegalPage, PlatformSetting


class SeedContentTests(TestCase):
    def test_seed_is_idempotent_and_seeds_phase_two_content(self):
        call_command("seed_content", verbosity=0)
        call_command("seed_content", verbosity=0)

        assert ConsultationCategory.objects.count() == 6
        assert LegalPage.objects.count() == 6
        assert FAQ.objects.count() == 16
        assert PlatformSetting.objects.count() == 1
        assert LegalPage.objects.filter(reviewed_by_legal=True).count() == 0
        assert BlogPost.objects.count() == 4
        assert BlogPost.objects.filter(is_published=True).count() == 0


class ContentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_content", verbosity=0)

    def test_faqs_are_grouped(self):
        response = self.client.get("/api/v1/faqs/")
        assert response.status_code == 200
        groups = response.json()["data"]
        assert {group["group"] for group in groups} == {
            "CONSULTATION",
            "POOJA",
            "PRODUCTS",
            "GENERAL",
        }
        assert all(group["items"] for group in groups)

    def test_legal_page_detail_flags_pending_legal_review(self):
        response = self.client.get("/api/v1/legal-pages/disclaimer/")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "Disclaimer"
        assert data["legal_review_pending"] is True
        assert "not a substitute" in data["content"].lower()

    def test_unknown_legal_page_returns_404(self):
        response = self.client.get("/api/v1/legal-pages/nope/")
        assert response.status_code == 404
        assert response.json()["code"] == "NOT_FOUND"

    def test_public_settings_exposes_contact_details(self):
        response = self.client.get("/api/v1/settings/public/")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["site_name"] == "Kundali Connect"
        assert data["whatsapp_number"]
        assert data["booking_hold_minutes"] == 15

    def test_contact_enquiry_is_saved(self):
        response = self.client.post(
            "/api/v1/contact-enquiries/",
            {
                "name": "Asha",
                "phone": "+919876543210",
                "email": "asha@example.com",
                "purpose": "KUNDALI_CONSULTATION",
                "message": "I would like to know more about career consultations.",
            },
            format="json",
        )
        assert response.status_code == 201
        assert ContactEnquiry.objects.count() == 1

    def test_contact_honeypot_discards_silently(self):
        response = self.client.post(
            "/api/v1/contact-enquiries/",
            {
                "name": "Bot",
                "phone": "+919876543210",
                "email": "bot@example.com",
                "purpose": "GENERAL",
                "message": "This is a spam message with a link.",
                "website": "http://spam.example.com",
            },
            format="json",
        )
        assert response.status_code == 201
        assert ContactEnquiry.objects.count() == 0

    def test_contact_message_must_be_substantive(self):
        response = self.client.post(
            "/api/v1/contact-enquiries/",
            {
                "name": "Asha",
                "phone": "+919876543210",
                "email": "asha@example.com",
                "purpose": "GENERAL",
                "message": "hi",
            },
            format="json",
        )
        assert response.status_code == 400
        assert "message" in response.json()["errors"]


class ContentAdminTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_content", verbosity=0)
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Saffron!2345",
            full_name="Admin",
            role=User.Role.SUPER_ADMIN,
            is_email_verified=True,
        )
        self.customer = User.objects.create_user(
            email="asha@example.com",
            password="Saffron!2345",
            full_name="Asha Verma",
            role=User.Role.CUSTOMER,
            is_email_verified=True,
        )
        self.astrologer = User.objects.create_user(
            email="astro@example.com",
            password="Saffron!2345",
            full_name="Astrologer",
            role=User.Role.ASTROLOGER,
            is_email_verified=True,
        )

    def test_blog_list_and_detail_hide_drafts(self):
        listing = self.client.get("/api/v1/blogs/")
        assert listing.status_code == 200
        assert listing.json()["data"] == []

        post = BlogPost.objects.get(slug="how-to-read-your-birth-chart")
        assert self.client.get(f"/api/v1/blogs/{post.slug}/").status_code == 404

        self.client.force_authenticate(self.admin)
        published = self.client.patch(
            f"/api/v1/admin/blogs/{post.id}/", {"is_published": True}, format="json"
        )
        assert published.status_code == 200
        assert published.json()["data"]["published_at"] is not None

        self.client.force_authenticate(None)
        data = self.client.get("/api/v1/blogs/").json()["data"]
        assert len(data) == 1
        assert data[0]["slug"] == post.slug
        assert data[0]["category_label"] == "Astrology"

        detail = self.client.get(f"/api/v1/blogs/{post.slug}/")
        assert detail.status_code == 200
        assert detail.json()["data"]["content"].startswith("# ")
        assert detail.json()["data"]["related"] == []

    def test_blog_list_filters_by_category_and_links_related_posts(self):
        first = BlogPost.objects.get(slug="how-to-read-your-birth-chart")
        second = BlogPost.objects.create(
            category=BlogPost.Category.ASTROLOGY,
            title="Understanding the dasha sequence",
            slug="understanding-the-dasha-sequence",
            excerpt="How planetary periods are ordered.",
            content="# Understanding the dasha sequence",
            is_published=True,
            published_at=timezone.now(),
        )
        BlogPost.objects.filter(pk=first.pk).update(
            is_published=True, published_at=timezone.now()
        )

        astrology = self.client.get("/api/v1/blogs/?category=ASTROLOGY").json()["data"]
        assert {item["slug"] for item in astrology} == {first.slug, second.slug}

        other = self.client.get("/api/v1/blogs/?category=POOJA").json()["data"]
        assert other == []

        detail = self.client.get(f"/api/v1/blogs/{first.slug}/").json()["data"]
        assert [item["slug"] for item in detail["related"]] == [second.slug]

    def test_admin_blog_create_generates_slug_and_audits(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            "/api/v1/admin/blogs/",
            {
                "category": "PRODUCTS",
                "title": "Why mantra japa works",
                "content": "# Why mantra japa works\n\nRepetition settles the mind.",
                "excerpt": "A short note on repetition.",
                "is_published": True,
            },
            format="json",
        )
        assert response.status_code == 201, response.content
        data = response.json()["data"]
        assert data["slug"] == "why-mantra-japa-works"
        assert data["published_at"] is not None
        assert AuditLog.objects.filter(action="content.blog.create").exists()

    def test_content_editors_are_super_admin_only(self):
        self.client.force_authenticate(self.customer)
        assert self.client.get("/api/v1/admin/blogs/").status_code == 403
        assert self.client.get("/api/v1/admin/faqs/").status_code == 403
        assert self.client.get("/api/v1/admin/legal-pages/").status_code == 403
        assert (
            self.client.post(
                "/api/v1/admin/blogs/",
                {"category": "PRODUCTS", "title": "x", "content": "y"},
                format="json",
            ).status_code
            == 403
        )

    def test_astrologer_can_update_contact_details_only(self):
        self.client.force_authenticate(self.astrologer)
        response = self.client.patch(
            "/api/v1/settings/admin/",
            {
                "support_email": "hello@kundaliconnect.example",
                "whatsapp_number": "+919999999999",
                "address": "New office, Ujjain",
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        assert response.json()["data"]["support_email"] == "hello@kundaliconnect.example"
        assert response.json()["data"]["whatsapp_number"] == "+919999999999"

        forbidden = self.client.patch(
            "/api/v1/settings/admin/",
            {"site_name": "Changed by astrologer"},
            format="json",
        )
        assert forbidden.status_code == 403

    def test_admin_faq_edit_hides_unpublished_entry(self):
        faq = FAQ.objects.first()
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f"/api/v1/admin/faqs/{faq.id}/", {"is_published": False}, format="json"
        )
        assert response.status_code == 200
        assert AuditLog.objects.filter(action="content.faq.update").exists()

        groups = self.client.get("/api/v1/faqs/").json()["data"]
        visible = [item["id"] for group in groups for item in group["items"]]
        assert str(faq.id) not in visible

    def test_admin_legal_page_version_and_review(self):
        page = LegalPage.objects.get(slug="disclaimer")
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f"/api/v1/admin/legal-pages/{page.slug}/",
            {"version": "1.1", "reviewed_by_legal": True},
            format="json",
        )
        assert response.status_code == 200
        page.refresh_from_db()
        assert page.version == "1.1"
        assert page.reviewed_by_legal is True
        assert AuditLog.objects.filter(action="content.legal.update").exists()

        detail = self.client.get("/api/v1/legal-pages/disclaimer/").json()["data"]
        assert detail["legal_review_pending"] is False
