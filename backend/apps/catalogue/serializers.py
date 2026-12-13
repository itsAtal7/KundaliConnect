from rest_framework import serializers
from django.utils.text import slugify

from .models import Category, Product, ProductImage


class CategorySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    parent = CategorySummarySerializer(read_only=True)

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "sort_order",
            "is_ujjain_special",
            "is_active",
        )
        read_only_fields = fields


class CategoryWriteSerializer(serializers.ModelSerializer):
    parent = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    slug = serializers.SlugField(required=False, allow_blank=True, max_length=170)

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "sort_order",
            "is_active",
            "is_ujjain_special",
        )
        read_only_fields = ("id",)

    def validate(self, attrs):
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if self.instance is not None:
            while parent is not None:
                if parent.pk == self.instance.pk:
                    raise serializers.ValidationError(
                        {"parent": ["A category cannot be nested beneath itself."]}
                    )
                parent = parent.parent
        return attrs

    def validate_slug(self, value):
        if not value:
            return value
        duplicate = Category.objects.filter(slug=value)
        if self.instance is not None:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError("A category with this slug already exists.")
        return value

    def create(self, validated_data):
        if not validated_data.get("slug"):
            validated_data["slug"] = self._unique_slug(validated_data["name"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if not validated_data.get("slug") and "name" in validated_data:
            validated_data["slug"] = self._unique_slug(
                validated_data["name"], instance=instance
            )
        return super().update(instance, validated_data)

    def _unique_slug(self, name, instance=None):
        base = slugify(name)[:160] or "category"
        candidate = base
        queryset = Category.objects.all()
        if instance is not None:
            queryset = queryset.exclude(pk=instance.pk)
        suffix = 2
        while queryset.filter(slug=candidate).exists():
            candidate = f"{base}-{suffix}"
            suffix += 1
        return candidate


class CategoryTreeSerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "is_ujjain_special",
            "children",
        )

    def get_children(self, obj):
        return CategoryTreeSerializer(
            obj.children.filter(is_active=True), many=True
        ).data


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ("id", "image_url", "alt_text", "is_primary", "sort_order")
        read_only_fields = fields


class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySummarySerializer(read_only=True)
    effective_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    stock_status = serializers.SerializerMethodField()
    primary_image = serializers.SerializerMethodField()
    secondary_image = serializers.SerializerMethodField()
    image_count = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "sku",
            "category",
            "price",
            "discount_price",
            "effective_price",
            "stock_status",
            "rating_avg",
            "rating_count",
            "is_active",
            "is_featured",
            "is_ujjain_special",
            "primary_image",
            "secondary_image",
            "image_count",
        )
        read_only_fields = fields

    def get_stock_status(self, obj):
        return "in_stock" if obj.is_in_stock else "out_of_stock"

    def get_primary_image(self, obj):
        images = list(obj.images.all())
        if not images:
            return None
        image = next((img for img in images if img.is_primary), images[0])
        return image.image_url

    def get_secondary_image(self, obj):
        """Another photo, for the card's hover preview."""
        images = list(obj.images.all())
        if len(images) < 2:
            return None
        primary = next((img for img in images if img.is_primary), images[0])
        other = next((img for img in images if img.pk != primary.pk), None)
        return other.image_url if other else None

    def get_image_count(self, obj):
        return len(obj.images.all())


class ProductWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = (
            "id",
            "category",
            "name",
            "sku",
            "short_description",
            "description",
            "material",
            "size_text",
            "weight_grams",
            "usage_instructions",
            "traditional_significance",
            "whats_included",
            "shipping_info",
            "return_policy_override",
            "price",
            "discount_price",
            "platform_fee_override",
            "gst_rate",
            "stock_quantity",
            "low_stock_threshold",
            "track_inventory",
            "is_active",
            "is_featured",
            "is_ujjain_special",
            "featured_rank",
        )

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate(self, attrs):
        price = attrs.get("price", getattr(self.instance, "price", None))
        discount = attrs.get(
            "discount_price", getattr(self.instance, "discount_price", None)
        )
        if discount is not None and price is not None and discount >= price:
            raise serializers.ValidationError(
                {"discount_price": ["Discount must be less than the price."]}
            )
        return attrs


class ProductImageWriteSerializer(serializers.Serializer):
    image_url = serializers.URLField(max_length=500)
    alt_text = serializers.CharField(required=False, allow_blank=True, max_length=200)
    is_primary = serializers.BooleanField(default=False)
    sort_order = serializers.IntegerField(default=0)


class ProductImageUploadSerializer(serializers.Serializer):
    alt_text = serializers.CharField(required=False, allow_blank=True, max_length=200)
    is_primary = serializers.BooleanField(default=False)
    sort_order = serializers.IntegerField(default=0)


class ProductDetailSerializer(ProductListSerializer):
    related = serializers.SerializerMethodField()
    images = ProductImageSerializer(many=True, read_only=True)
    reviews = serializers.SerializerMethodField()
    review_summary = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + (
            "short_description",
            "description",
            "material",
            "size_text",
            "weight_grams",
            "usage_instructions",
            "traditional_significance",
            "whats_included",
            "gst_rate",
            "stock_quantity",
            "images",
            "reviews",
            "review_summary",
            "related",
        )
        read_only_fields = fields

    def get_reviews(self, obj):
        from apps.orders.serializers import PublicReviewSerializer

        reviews = obj.reviews.filter(status="APPROVED").select_related("user")[:10]
        return PublicReviewSerializer(reviews, many=True).data

    def get_review_summary(self, obj):
        from django.db.models import Count

        rows = (
            obj.reviews.filter(status="APPROVED")
            .values("rating")
            .annotate(count=Count("id"))
        )
        breakdown = {str(star): 0 for star in range(1, 6)}
        for row in rows:
            breakdown[str(row["rating"])] = row["count"]
        return {
            "rating_avg": str(obj.rating_avg) if obj.rating_avg is not None else None,
            "rating_count": obj.rating_count,
            "breakdown": breakdown,
        }

    def get_related(self, obj):
        siblings = (
            Product.objects.filter(
                category=obj.category, is_active=True, deleted_at__isnull=True
            )
            .exclude(pk=obj.pk)
            .prefetch_related("images", "category")[:3]
        )
        return ProductListSerializer(siblings, many=True).data
