from django.urls import path

from .views import (
    BlogPostAdminViewSet,
    BlogPostDetailView,
    BlogPostListView,
    ContactEnquiryAdminViewSet,
    ContactEnquiryCreateView,
    FAQAdminViewSet,
    FAQListView,
    LegalPageAdminViewSet,
    LegalPageDetailView,
    LegalPageListView,
    PublicSettingsView,
    TestimonialAdminViewSet,
    TestimonialListView,
)

urlpatterns = [
    path("faqs/", FAQListView.as_view(), name="faq-list"),
    path("legal-pages/", LegalPageListView.as_view(), name="legal-page-list"),
    path(
        "legal-pages/<slug:slug>/",
        LegalPageDetailView.as_view(),
        name="legal-page-detail",
    ),
    path("blogs/", BlogPostListView.as_view(), name="blog-post-list"),
    path("blogs/<slug:slug>/", BlogPostDetailView.as_view(), name="blog-post-detail"),
    path(
        "contact-enquiries/",
        ContactEnquiryCreateView.as_view(),
        name="contact-enquiry",
    ),
    path("settings/public/", PublicSettingsView.as_view(), name="public-settings"),
    path("testimonials/", TestimonialListView.as_view(), name="testimonial-list"),
    path(
        "admin/testimonials/",
        TestimonialAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-testimonial-list",
    ),
    path(
        "admin/testimonials/<uuid:pk>/",
        TestimonialAdminViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="admin-testimonial-detail",
    ),
    path(
        "admin/contact-enquiries/",
        ContactEnquiryAdminViewSet.as_view({"get": "list"}),
        name="admin-contact-enquiry-list",
    ),
    path(
        "admin/contact-enquiries/<uuid:pk>/",
        ContactEnquiryAdminViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="admin-contact-enquiry-detail",
    ),
    # Admin editors (Phase 6). Super Admin only, every write is audited.
    path(
        "admin/blogs/",
        BlogPostAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-blog-post-list",
    ),
    path(
        "admin/blogs/<uuid:pk>/",
        BlogPostAdminViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="admin-blog-post-detail",
    ),
    path(
        "admin/faqs/",
        FAQAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-faq-list",
    ),
    path(
        "admin/faqs/<uuid:pk>/",
        FAQAdminViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="admin-faq-detail",
    ),
    path(
        "admin/legal-pages/",
        LegalPageAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-legal-page-list",
    ),
    path(
        "admin/legal-pages/<slug:slug>/",
        LegalPageAdminViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="admin-legal-page-detail",
    ),
]
