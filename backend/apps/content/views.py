from django.utils.text import slugify
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import record as audit_record
from apps.common.permissions import IsAstrologerOrAdmin, IsSuperAdmin

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from apps.accounts.models import User
from apps.common.exceptions import PermissionDenied

from .models import (
    BlogPost,
    ContactEnquiry,
    FAQ,
    LegalPage,
    PlatformSetting,
    Testimonial,
)
from .serializers import (
    AdminSettingsSerializer,
    BlogPostDetailSerializer,
    BlogPostSummarySerializer,
    BlogPostWriteSerializer,
    ContactEnquiryAdminSerializer,
    ContactEnquirySerializer,
    FAQAdminSerializer,
    FAQSerializer,
    LegalPageAdminSerializer,
    LegalPageSerializer,
    LegalPageSummarySerializer,
    PublicSettingsSerializer,
    TestimonialAdminSerializer,
    TestimonialSerializer,
)

GROUP_LABELS = {
    FAQ.Group.CONSULTATION: "Kundali consultation",
    FAQ.Group.POOJA: "Pooja & Anushthan",
    FAQ.Group.PRODUCTS: "Sacred products",
    FAQ.Group.GENERAL: "General",
}


class FAQListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        entries = FAQ.objects.filter(is_published=True)
        groups = []
        for group, label in GROUP_LABELS.items():
            items = [item for item in entries if item.group == group]
            if items:
                groups.append(
                    {
                        "group": group,
                        "label": label,
                        "items": FAQSerializer(items, many=True).data,
                    }
                )
        return Response({"success": True, "message": "OK", "data": groups})


class LegalPageListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = LegalPageSummarySerializer
    pagination_class = None

    def get_queryset(self):
        return LegalPage.objects.filter(is_published=True)


class LegalPageDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        page = LegalPage.objects.filter(slug=slug, is_published=True).first()
        if page is None:
            return Response(
                {
                    "success": False,
                    "message": "Policy page not found.",
                    "code": "NOT_FOUND",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": LegalPageSerializer(page).data,
            }
        )


class BlogPostListView(generics.ListAPIView):
    """Public Knowledge Centre list: published posts only (FR-SITE-04)."""

    permission_classes = [AllowAny]
    serializer_class = BlogPostSummarySerializer

    def get_queryset(self):
        queryset = BlogPost.objects.filter(
            is_published=True, published_at__isnull=False
        )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category.upper())
        return queryset


class BlogPostDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        post = (
            BlogPost.objects.filter(
                slug=slug, is_published=True, published_at__isnull=False
            )
            .prefetch_related("updated_by")
            .first()
        )
        if post is None:
            return Response(
                {
                    "success": False,
                    "message": "Post not found.",
                    "code": "NOT_FOUND",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": BlogPostDetailSerializer(post).data,
            }
        )


class ContactEnquiryCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "contact"

    def post(self, request):
        serializer = ContactEnquirySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data.pop("website", ""):
            # Honeypot tripped: accept silently, persist nothing.
            return Response(
                {
                    "success": True,
                    "message": "Thank you — we will get back to you shortly.",
                    "data": None,
                },
                status=status.HTTP_201_CREATED,
            )
        enquiry = ContactEnquiry.objects.create(**data)
        return Response(
            {
                "success": True,
                "message": "Thank you — we will get back to you shortly.",
                "data": {"id": str(enquiry.id)},
            },
            status=status.HTTP_201_CREATED,
        )


class PublicSettingsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        settings_row = PlatformSetting.load()
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": PublicSettingsSerializer(settings_row).data,
            }
        )


class AdminSettingsView(APIView):
    """Read and update public platform settings for astrologers and admins."""

    permission_classes = [IsAstrologerOrAdmin]

    def get(self, request):
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": PublicSettingsSerializer(PlatformSetting.load()).data,
            }
        )

    def patch(self, request):
        contact_fields = {
            "support_email",
            "support_phone",
            "whatsapp_number",
            "address",
        }
        if request.user.role == User.Role.ASTROLOGER and set(request.data) - contact_fields:
            raise PermissionDenied("Astrologers may update public contact details only.")
        row = PlatformSetting.load()
        serializer = AdminSettingsSerializer(row, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        before = PublicSettingsSerializer(row).data
        row = serializer.save(updated_by=request.user)
        audit_record(
            actor=request.user,
            action="settings.update",
            entity_type="platform_setting",
            entity_id=str(row.pk),
            request=request,
            before=dict(before),
            after=dict(PublicSettingsSerializer(row).data),
        )
        return Response(
            {
                "success": True,
                "message": "Settings updated.",
                "data": PublicSettingsSerializer(row).data,
            }
        )


class TestimonialListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = TestimonialSerializer
    queryset = Testimonial.objects.filter(is_published=True)


class TestimonialAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = TestimonialAdminSerializer
    queryset = Testimonial.objects.all()

    def perform_create(self, serializer):
        entry = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.testimonial.create",
            entity_type="Testimonial",
            entity_id=entry.id,
            request=self.request,
            after={"name": entry.name, "is_published": entry.is_published},
        )

    def perform_update(self, serializer):
        entry = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.testimonial.update",
            entity_type="Testimonial",
            entity_id=entry.id,
            request=self.request,
            after={"name": entry.name, "is_published": entry.is_published},
        )

    def perform_destroy(self, instance):
        audit_record(
            actor=self.request.user,
            action="content.testimonial.delete",
            entity_type="Testimonial",
            entity_id=instance.id,
            request=self.request,
            before={"name": instance.name},
        )
        instance.delete()


class ContactEnquiryAdminViewSet(viewsets.ModelViewSet):
    """Support inbox: read the message and move it through the triage states."""

    permission_classes = [IsSuperAdmin]
    serializer_class = ContactEnquiryAdminSerializer
    queryset = ContactEnquiry.objects.all()
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()
        enquiry_status = self.request.query_params.get("status")
        if enquiry_status:
            queryset = queryset.filter(status=enquiry_status)
        return queryset

    def perform_update(self, serializer):
        enquiry = serializer.save()
        if enquiry.status == ContactEnquiry.Status.RESOLVED and enquiry.resolved_at is None:
            enquiry.resolved_at = timezone.now()
            enquiry.save(update_fields=["resolved_at", "updated_at"])
        audit_record(
            actor=self.request.user,
            action="content.contact.update",
            entity_type="ContactEnquiry",
            entity_id=enquiry.id,
            request=self.request,
            after={"status": enquiry.status},
        )


class SitemapView(APIView):
    """Public XML sitemap for search engines."""

    permission_classes = [AllowAny]
    base = getattr(settings, "FRONTEND_URL", "").rstrip("/")

    def get(self, request):
        from apps.astrologers.models import AstrologerProfile
        from apps.catalogue.models import Product
        from apps.pooja.models import PoojaService

        paths = [
            "/",
            "/about",
            "/remedies",
            "/faq",
            "/contact",
            "/astrologers",
            "/pooja",
            "/shop",
            "/ujjain-specials",
            "/blogs",
            "/daily-panchang",
            "/monthly-panchang",
            "/festivals",
        ]
        from apps.panchang.models import PanchangCity

        paths += [
            f"/daily-panchang/{slug}"
            for slug in PanchangCity.objects.filter(is_active=True).values_list(
                "slug", flat=True
            )
        ]
        paths += [
            f"/shop/{slug}"
            for slug in Product.objects.filter(
                is_active=True, deleted_at__isnull=True
            ).values_list("slug", flat=True)
        ]
        paths += [
            f"/pooja/{slug}"
            for slug in PoojaService.objects.filter(is_active=True).values_list(
                "slug", flat=True
            )
        ]
        paths += [
            f"/astrologers/{slug}"
            for slug in AstrologerProfile.objects.filter(
                verification_status="VERIFIED"
            ).values_list("slug", flat=True)
        ]
        paths += [
            f"/blogs/{slug}"
            for slug in BlogPost.objects.filter(is_published=True).values_list(
                "slug", flat=True
            )
        ]
        paths += [
            f"/legal/{slug}"
            for slug in LegalPage.objects.filter(is_published=True).values_list(
                "slug", flat=True
            )
        ]
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        for path in paths:
            lines.append(f"<url><loc>{self.base}{path}</loc></url>")
        lines.append("</urlset>")
        return HttpResponse("\n".join(lines), content_type="application/xml")


class RobotsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        base = getattr(settings, "FRONTEND_URL", "").rstrip("/")
        body = "\n".join(
            [
                "User-agent: *",
                "Allow: /",
                "Disallow: /admin/",
                "Disallow: /astrologer/",
                "Disallow: /dashboard",
                "Disallow: /cart",
                "Disallow: /checkout",
                "Disallow: /messages",
                "",
                f"Sitemap: {base}/sitemap.xml",
            ]
        )
        return HttpResponse(body, content_type="text/plain")


class BlogPostAdminViewSet(viewsets.ModelViewSet):
    """Admin editor for the Knowledge Centre; drafts stay private."""

    permission_classes = [IsSuperAdmin]
    serializer_class = BlogPostWriteSerializer
    queryset = BlogPost.objects.all()

    def _unique_slug(self, title, instance=None):
        base = slugify(title)[:180] or "post"
        candidate = base
        queryset = BlogPost.objects.all()
        if instance is not None:
            queryset = queryset.exclude(pk=instance.pk)
        counter = 2
        while queryset.filter(slug=candidate).exists():
            candidate = f"{base}-{counter}"
            counter += 1
        return candidate

    def perform_create(self, serializer):
        slug = serializer.validated_data.get("slug") or self._unique_slug(
            serializer.validated_data["title"]
        )
        post = serializer.save(slug=slug, updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.blog.create",
            entity_type="BlogPost",
            entity_id=post.id,
            request=self.request,
            after={"title": post.title, "slug": post.slug, "is_published": post.is_published},
        )

    def perform_update(self, serializer):
        slug = serializer.validated_data.get("slug")
        if not slug and "title" in serializer.validated_data:
            slug = self._unique_slug(
                serializer.validated_data["title"], instance=serializer.instance
            )
        post = serializer.save(
            **({"slug": slug} if slug else {}), updated_by=self.request.user
        )
        audit_record(
            actor=self.request.user,
            action="content.blog.update",
            entity_type="BlogPost",
            entity_id=post.id,
            request=self.request,
            after={"title": post.title, "slug": post.slug, "is_published": post.is_published},
        )

    def perform_destroy(self, instance):
        audit_record(
            actor=self.request.user,
            action="content.blog.delete",
            entity_type="BlogPost",
            entity_id=instance.id,
            request=self.request,
            before={"title": instance.title, "slug": instance.slug},
        )
        instance.delete()


class FAQAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = FAQAdminSerializer
    queryset = FAQ.objects.all()

    def perform_create(self, serializer):
        entry = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.faq.create",
            entity_type="FAQ",
            entity_id=entry.id,
            request=self.request,
            after={"question": entry.question, "group": entry.group},
        )

    def perform_update(self, serializer):
        entry = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.faq.update",
            entity_type="FAQ",
            entity_id=entry.id,
            request=self.request,
            after={"question": entry.question, "is_published": entry.is_published},
        )

    def perform_destroy(self, instance):
        audit_record(
            actor=self.request.user,
            action="content.faq.delete",
            entity_type="FAQ",
            entity_id=instance.id,
            request=self.request,
            before={"question": instance.question},
        )
        instance.delete()


class LegalPageAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = LegalPageAdminSerializer
    queryset = LegalPage.objects.all()
    lookup_field = "slug"

    def perform_create(self, serializer):
        page = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.legal.create",
            entity_type="LegalPage",
            entity_id=page.id,
            request=self.request,
            after={"slug": page.slug, "version": page.version},
        )

    def perform_update(self, serializer):
        page = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="content.legal.update",
            entity_type="LegalPage",
            entity_id=page.id,
            request=self.request,
            after={
                "slug": page.slug,
                "version": page.version,
                "reviewed_by_legal": page.reviewed_by_legal,
            },
        )

    def perform_destroy(self, instance):
        audit_record(
            actor=self.request.user,
            action="content.legal.delete",
            entity_type="LegalPage",
            entity_id=instance.id,
            request=self.request,
            before={"slug": instance.slug, "version": instance.version},
        )
        instance.delete()
