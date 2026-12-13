from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.audit.services import record as audit_record
from apps.common.exceptions import APIError, NotFound
from apps.common.permissions import IsAstrologerOrAdmin

from .media import delete_product_image_file, save_product_image
from .models import Category, Product, ProductImage
from .serializers import (
    CategorySerializer,
    CategoryTreeSerializer,
    CategoryWriteSerializer,
    ProductDetailSerializer,
    ProductImageUploadSerializer,
    ProductImageWriteSerializer,
    ProductListSerializer,
    ProductWriteSerializer,
)

PRODUCT_ORDERING = {
    "price": "price",
    "-price": "-price",
    "created_at": "created_at",
    "-created_at": "-created_at",
    "name": "name",
    "-name": "-name",
    "popularity": "-sold_count",
    "rating": "-rating_avg",
}


class CategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAstrologerOrAdmin()]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return CategoryWriteSerializer
        return CategorySerializer

    def get_queryset(self):
        queryset = Category.objects.select_related("parent")
        can_manage = getattr(self.request.user, "role", None) in {
            "SUPER_ADMIN",
            "ASTROLOGER",
        }
        include_inactive = (
            str(self.request.query_params.get("include_inactive", "")).lower()
            in {"1", "true", "yes"}
        )
        if not can_manage or (
            self.request.method in ("GET", "HEAD", "OPTIONS") and not include_inactive
        ):
            queryset = queryset.filter(is_active=True)
        return queryset

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        category.is_active = False
        category.save(update_fields=["is_active", "updated_at"])
        audit_record(
            actor=request.user,
            action="category.deactivate",
            entity_type="category",
            entity_id=str(category.id),
            request=request,
            after={"name": category.name, "is_active": False},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if request.query_params.get("tree", "").lower() in {"1", "true", "yes"}:
            roots = queryset.filter(parent__isnull=True)
            return Response(CategoryTreeSerializer(roots, many=True).data)
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        category = serializer.save()
        audit_record(
            actor=self.request.user,
            action="category.create",
            entity_type="category",
            entity_id=str(category.id),
            request=self.request,
            after={"name": category.name, "slug": category.slug},
        )

    def perform_update(self, serializer):
        category = serializer.save()
        audit_record(
            actor=self.request.user,
            action="category.update",
            entity_type="category",
            entity_id=str(category.id),
            request=self.request,
            after={"name": category.name, "slug": category.slug},
        )


class ProductViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAstrologerOrAdmin()]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return ProductWriteSerializer
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductListSerializer

    def get_queryset(self):
        base = Product.objects.select_related("category").prefetch_related("images")
        user = self.request.user
        staff_can_see_hidden = (
            getattr(user, "role", None) in {"SUPER_ADMIN", "ASTROLOGER"}
            and str(self.request.query_params.get("include_inactive", "")).lower()
            in {"1", "true", "yes"}
        )
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            queryset = base.filter(deleted_at__isnull=True)
        elif staff_can_see_hidden:
            queryset = base.filter(deleted_at__isnull=True)
        else:
            queryset = base.filter(is_active=True, deleted_at__isnull=True)
        params = self.request.query_params

        category = params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)

        search = params.get("q")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(short_description__icontains=search)
                | Q(sku__icontains=search)
            )

        min_price = params.get("min_price")
        max_price = params.get("max_price")
        if min_price or max_price:
            queryset = queryset.annotate(
                effective_price_value=Coalesce("discount_price", "price")
            )
            if min_price:
                queryset = queryset.filter(effective_price_value__gte=min_price)
            if max_price:
                queryset = queryset.filter(effective_price_value__lte=max_price)

        if params.get("in_stock", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(stock_quantity__gt=0)
        if params.get("is_featured", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(is_featured=True)
        if params.get("is_ujjain_special", "").lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(is_ujjain_special=True)

        ordering = PRODUCT_ORDERING.get(params.get("ordering", ""))
        if ordering:
            queryset = queryset.order_by(ordering)
        return queryset

    def perform_create(self, serializer):
        product = serializer.save(
            owner=self.request.user,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        audit_record(
            actor=self.request.user,
            action="product.create",
            entity_type="product",
            entity_id=str(product.id),
            after={"name": product.name, "price": str(product.price)},
            request=self.request,
        )

    def perform_update(self, serializer):
        product = serializer.save(updated_by=self.request.user)
        audit_record(
            actor=self.request.user,
            action="product.update",
            entity_type="product",
            entity_id=str(product.id),
            after={"name": product.name, "price": str(product.price)},
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        product = self.get_object()
        product.deleted_at = timezone.now()
        product.is_active = False
        product.save(update_fields=["deleted_at", "is_active", "updated_at"])
        audit_record(
            actor=request.user,
            action="product.delete",
            entity_type="product",
            entity_id=str(product.id),
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["patch"], url_path="stock")
    def stock(self, request, slug=None):
        product = self.get_object()
        raw = request.data.get("stock_quantity")
        try:
            quantity = int(raw)
        except (TypeError, ValueError):
            raise APIError(
                "Enter a whole number.",
                code="VALIDATION_ERROR",
                errors={"stock_quantity": ["Enter a whole number."]},
            )
        if quantity < product.reserved_quantity:
            raise APIError(
                "Stock cannot be lower than the quantity reserved by pending orders.",
                code="VALIDATION_ERROR",
                errors={"stock_quantity": ["Too low."]},
            )
        before = product.stock_quantity
        product.stock_quantity = quantity
        product.save(update_fields=["stock_quantity", "updated_at"])
        audit_record(
            actor=request.user,
            action="product.stock_adjust",
            entity_type="product",
            entity_id=str(product.id),
            before={"stock_quantity": before},
            after={"stock_quantity": quantity},
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": "Stock updated.",
                "data": ProductDetailSerializer(product).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="images")
    def images(self, request, slug=None):
        product = self.get_object()
        upload = request.FILES.get("image")
        if upload is not None:
            serializer = ProductImageUploadSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            payload = dict(serializer.validated_data)
            payload["image_url"] = save_product_image(product, upload, request=request)
            payload.setdefault("alt_text", product.name)
        else:
            serializer = ProductImageWriteSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            payload = dict(serializer.validated_data)
        if payload.get("is_primary"):
            product.images.update(is_primary=False)
        image = ProductImage.objects.create(product=product, **payload)
        return Response(
            {
                "success": True,
                "message": "Image added.",
                "data": {
                    "id": str(image.id),
                    "image_url": image.image_url,
                    "alt_text": image.alt_text,
                    "is_primary": image.is_primary,
                    "sort_order": image.sort_order,
                },
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"images/(?P<image_id>[^/.]+)",
    )
    def image_delete(self, request, slug=None, image_id=None):
        product = self.get_object()
        image = product.images.filter(pk=image_id).first()
        if image is None:
            raise NotFound("Image not found.")
        image_url = image.image_url
        image.delete()
        delete_product_image_file(image_url)
        return Response(status=status.HTTP_204_NO_CONTENT)
