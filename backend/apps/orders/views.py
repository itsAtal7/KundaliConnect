import uuid

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address, User
from apps.catalogue.models import Product
from apps.common.exceptions import APIError, BusinessRuleViolation, NotFound
from apps.common.permissions import IsAstrologerOrAdmin, IsCustomer

from .invoices import invoice_filename, render_invoice
from .models import AstrologerReview, CartItem, Order, ProductReview
from .reviews import (
    moderate_astrologer_review,
    moderate_review,
    submit_astrologer_review,
    submit_review,
)
from .serializers import (
    AddressSerializer,
    AstrologerReviewModerationSerializer,
    AstrologerReviewPublicSerializer,
    AstrologerReviewWriteSerializer,
    CartAddSerializer,
    CartMergeSerializer,
    CartUpdateSerializer,
    CheckoutSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    OrderStatusSerializer,
    ProductReviewWriteSerializer,
    PublicReviewSerializer,
    ReturnRequestSerializer,
    ReviewModerateSerializer,
    ReviewModerationSerializer,
    ShipmentCreateSerializer,
    TrackOrderSerializer,
)
from .services import (
    add_item,
    cancel_order,
    cart_payload,
    checkout,
    create_shipment,
    get_cart,
    merge_cart,
    track_order,
    transition_order,
    update_item,
)


def _is_staff(user) -> bool:
    return bool(
        getattr(user, "is_authenticated", False)
        and user.role in {User.Role.SUPER_ADMIN, User.Role.ASTROLOGER}
    )


class AddressViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = AddressSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        make_default = serializer.validated_data.get("is_default") or not Address.objects.filter(
            user=self.request.user
        ).exists()
        if make_default:
            Address.objects.filter(user=self.request.user).update(is_default=False)
        serializer.save(user=self.request.user, is_default=make_default)

    def perform_update(self, serializer):
        if serializer.validated_data.get("is_default"):
            Address.objects.filter(user=self.request.user).update(is_default=False)
        serializer.save()


class CartView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cart = get_cart(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.headers.get("X-Cart-Token"),
        )
        return Response({"success": True, "message": "OK", "data": cart_payload(cart)})

    def delete(self, request):
        cart = get_cart(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.headers.get("X-Cart-Token"),
        )
        if cart is not None:
            cart.items.all().delete()
        return Response({"success": True, "message": "Cart cleared", "data": cart_payload(cart)})


class CartItemsView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CartAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        token = request.headers.get("X-Cart-Token")
        if user is None and not token:
            token = uuid.uuid4().hex
        cart = get_cart(user=user, session_key=token, create=True)
        add_item(
            cart,
            serializer.validated_data["product_id"],
            serializer.validated_data["quantity"],
        )
        response = Response(
            {"success": True, "message": "Added to cart", "data": cart_payload(cart)},
            status=status.HTTP_201_CREATED,
        )
        if user is None:
            response["X-Cart-Token"] = cart.session_key
        return response


class CartItemDetailView(APIView):
    permission_classes = [AllowAny]

    def _cart(self, request):
        cart = get_cart(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.headers.get("X-Cart-Token"),
        )
        if cart is None:
            raise NotFound("Cart not found.")
        return cart

    def patch(self, request, item_id):
        serializer = CartUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = self._cart(request)
        update_item(cart, item_id, serializer.validated_data["quantity"])
        return Response({"success": True, "message": "Cart updated", "data": cart_payload(cart)})

    def delete(self, request, item_id):
        cart = self._cart(request)
        CartItem.objects.filter(cart=cart, pk=item_id).delete()
        return Response({"success": True, "message": "Item removed", "data": cart_payload(cart)})


class CartMergeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CartMergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = merge_cart(request.user, serializer.validated_data["cart_token"])
        return Response({"success": True, "message": "Cart merged", "data": cart_payload(cart)})


class CheckoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        order, intent = checkout(
            user,
            serializer.validated_data,
            idempotency_key=request.headers.get("Idempotency-Key"),
        )
        data = OrderDetailSerializer(order).data
        data["payment"] = intent
        return Response(
            {
                "success": True,
                "message": "Order created. Complete payment to confirm it.",
                "data": data,
            },
            status=status.HTTP_201_CREATED,
        )


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    lookup_field = "order_number"
    serializer_class = OrderListSerializer

    def get_serializer_class(self):
        if self.action == "list":
            return OrderListSerializer
        return OrderDetailSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Order.objects.prefetch_related(
            "items", "history", "shipment", "refunds"
        ).select_related("customer")
        if not _is_staff(user):
            queryset = queryset.filter(customer=user)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        payment_status = self.request.query_params.get("payment_status")
        if payment_status:
            queryset = queryset.filter(payment_status=payment_status)
        return queryset

    @action(detail=True, methods=["post"])
    def cancel(self, request, order_number=None):
        order = self.get_object()
        if not _is_staff(request.user) and order.customer_id != request.user.id:
            raise NotFound("Order not found.")
        order = cancel_order(
            order, actor=request.user, reason=request.data.get("reason", "")
        )
        return Response(
            {
                "success": True,
                "message": "Order cancelled.",
                "data": OrderDetailSerializer(order).data,
            }
        )

    @action(detail=True, methods=["get"], url_path="invoice")
    def invoice(self, request, order_number=None):
        order = self.get_object()
        if order.payment_status not in {
            Order.PaymentStatus.PAID,
            Order.PaymentStatus.PARTIALLY_REFUNDED,
            Order.PaymentStatus.REFUNDED,
        }:
            raise BusinessRuleViolation(
                "An invoice is available after payment is captured.",
                code="PAYMENT_REQUIRED",
            )
        response = HttpResponse(
            render_invoice(order), content_type="application/pdf"
        )
        response["Content-Disposition"] = (
            f'inline; filename="{invoice_filename(order)}"'
        )
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=True, methods=["post"], url_path="return")
    def return_request(self, request, order_number=None):
        order = self.get_object()
        if order.customer_id != request.user.id:
            raise NotFound("Order not found.")
        serializer = ReturnRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if order.status != Order.Status.DELIVERED:
            raise BusinessRuleViolation(
                "A return can be requested after delivery only.",
                code="INVALID_TRANSITION",
            )
        shipment = getattr(order, "shipment", None)
        if shipment is None or shipment.delivered_at is None:
            raise BusinessRuleViolation(
                "Delivery date is not recorded yet.", code="INVALID_TRANSITION"
            )
        if (timezone.now() - shipment.delivered_at).days > settings.RETURN_WINDOW_DAYS:
            raise BusinessRuleViolation(
                "The return window has closed.", code="RETURN_WINDOW_CLOSED"
            )
        order = transition_order(
            order,
            Order.Status.RETURN_REQUESTED,
            request.user,
            serializer.validated_data["reason"],
        )
        return Response(
            {
                "success": True,
                "message": "Return requested.",
                "data": OrderDetailSerializer(order).data,
            }
        )


class AdminOrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAstrologerOrAdmin]
    lookup_field = "order_number"
    serializer_class = OrderDetailSerializer

    def get_queryset(self):
        queryset = Order.objects.prefetch_related(
            "items", "history", "shipment"
        ).select_related("customer")
        params = self.request.query_params
        status_filter = params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = params.get("q")
        if search:
            from django.db.models import Q

            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(contact_email__icontains=search)
                | Q(contact_phone__icontains=search)
            )
        return queryset

    @action(detail=True, methods=["post"])
    def status(self, request, order_number=None):
        order = self.get_object()
        serializer = OrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        if new_status not in {choice[0] for choice in Order.Status.choices}:
            raise APIError(
                "Unknown order status.",
                code="VALIDATION_ERROR",
                errors={"status": ["Choose a valid status."]},
            )
        order = transition_order(
            order,
            new_status,
            request.user,
            serializer.validated_data.get("note", ""),
        )
        return Response(
            {
                "success": True,
                "message": "Order status updated.",
                "data": OrderDetailSerializer(order).data,
            }
        )

    @action(detail=True, methods=["post"])
    def shipment(self, request, order_number=None):
        order = self.get_object()
        serializer = ShipmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shipment = create_shipment(order, serializer.validated_data, request.user)
        return Response(
            {
                "success": True,
                "message": "Shipment saved.",
                "data": {
                    "shipment": {
                        "carrier": shipment.carrier,
                        "awb": shipment.awb,
                        "tracking_url": shipment.tracking_url,
                        "expected_delivery": shipment.expected_delivery,
                    }
                },
            }
        )


class ProductReviewListCreateView(APIView):
    """Public approved reviews; customers submit reviews for moderation."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomer()]
        return [AllowAny()]

    def _product(self, slug):
        product = Product.objects.filter(
            slug=slug, is_active=True, deleted_at__isnull=True
        ).first()
        if product is None:
            raise NotFound("Product not found.")
        return product

    def get(self, request, slug):
        from django.db.models import Count

        product = self._product(slug)
        reviews = product.reviews.filter(status=ProductReview.Status.APPROVED)
        rows = reviews.values("rating").annotate(count=Count("id"))
        breakdown = {str(star): 0 for star in range(1, 6)}
        for row in rows:
            breakdown[str(row["rating"])] = row["count"]
        summary = {
            "rating_avg": str(product.rating_avg) if product.rating_avg else None,
            "rating_count": product.rating_count,
            "breakdown": breakdown,
        }
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "summary": summary,
                    "results": PublicReviewSerializer(
                        reviews.select_related("user")[:20], many=True
                    ).data,
                },
            }
        )

    def post(self, request, slug):
        product = self._product(slug)
        serializer = ProductReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = submit_review(
            request.user,
            product,
            order_item_id=serializer.validated_data.get("order_item_id"),
            rating=serializer.validated_data["rating"],
            title=serializer.validated_data.get("title", ""),
            body=serializer.validated_data["body"],
        )
        return Response(
            {
                "success": True,
                "message": "Thank you. Your review is awaiting moderation.",
                "data": ReviewModerationSerializer(review).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ReviewModerationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAstrologerOrAdmin]
    serializer_class = ReviewModerationSerializer

    def get_queryset(self):
        queryset = ProductReview.objects.select_related(
            "product", "user", "order_item__order"
        )
        params = self.request.query_params
        review_status = params.get("status")
        if review_status:
            queryset = queryset.filter(status=review_status)
        product_slug = params.get("product")
        if product_slug:
            queryset = queryset.filter(product__slug=product_slug)
        return queryset

    @action(detail=True, methods=["post"])
    def moderate(self, request, pk=None):
        review = self.get_object()
        serializer = ReviewModerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = moderate_review(
            review,
            actor=request.user,
            status=serializer.validated_data["status"],
            note=serializer.validated_data.get("note", ""),
        )
        return Response(
            {
                "success": True,
                "message": "Review moderated.",
                "data": ReviewModerationSerializer(review).data,
            }
        )


class AstrologerReviewListCreateView(APIView):
    """Public approved reviews; logged-in customers may submit for moderation."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomer()]
        return [AllowAny()]

    def _astrologer(self, slug):
        from apps.astrologers.models import AstrologerProfile

        astrologer = AstrologerProfile.objects.filter(
            slug=slug,
            verification_status=AstrologerProfile.Verification.VERIFIED,
            user__is_active=True,
        ).first()
        if astrologer is None:
            raise NotFound("Astrologer not found.")
        return astrologer

    def get(self, request, slug):
        from django.db.models import Avg, Count

        astrologer = self._astrologer(slug)
        reviews = astrologer.reviews.filter(status=AstrologerReview.Status.APPROVED)
        stats = reviews.aggregate(average=Avg("rating"), total=Count("id"))
        rows = reviews.values("rating").annotate(count=Count("id"))
        breakdown = {str(star): 0 for star in range(1, 6)}
        for row in rows:
            breakdown[str(row["rating"])] = row["count"]

        my_review = None
        if request.user.is_authenticated:
            own = astrologer.reviews.filter(user=request.user).first()
            if own is not None:
                my_review = {
                    "id": str(own.id),
                    "rating": own.rating,
                    "title": own.title,
                    "body": own.body,
                    "status": own.status,
                    "created_at": own.created_at,
                }

        return Response(
            {
                "success": True,
                "message": "OK",
                "data": {
                    "summary": {
                        "rating_avg": (
                            f'{stats["average"]:.2f}' if stats["average"] is not None else None
                        ),
                        "rating_count": stats["total"] or 0,
                        "breakdown": breakdown,
                    },
                    "results": AstrologerReviewPublicSerializer(
                        reviews.select_related("user")[:20], many=True
                    ).data,
                    "my_review": my_review,
                },
            }
        )

    def post(self, request, slug):
        astrologer = self._astrologer(slug)
        serializer = AstrologerReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = submit_astrologer_review(
            request.user,
            astrologer,
            rating=serializer.validated_data["rating"],
            title=serializer.validated_data.get("title", ""),
            body=serializer.validated_data["body"],
        )
        return Response(
            {
                "success": True,
                "message": "Thank you. Your review is awaiting moderation.",
                "data": AstrologerReviewModerationSerializer(review).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AstrologerReviewModerationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAstrologerOrAdmin]
    serializer_class = AstrologerReviewModerationSerializer

    def get_queryset(self):
        queryset = AstrologerReview.objects.select_related("astrologer", "user")
        review_status = self.request.query_params.get("status")
        if review_status:
            queryset = queryset.filter(status=review_status)
        return queryset

    @action(detail=True, methods=["post"])
    def moderate(self, request, pk=None):
        review = self.get_object()
        serializer = ReviewModerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = moderate_astrologer_review(
            review,
            actor=request.user,
            status=serializer.validated_data["status"],
            note=serializer.validated_data.get("note", ""),
        )
        return Response(
            {
                "success": True,
                "message": "Review moderated.",
                "data": AstrologerReviewModerationSerializer(review).data,
            }
        )


class TrackOrderView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = TrackOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = track_order(
            serializer.validated_data["order_number"],
            serializer.validated_data["contact"],
        )
        data = {
            "order_number": order.order_number,
            "status": order.status,
            "payment_status": order.payment_status,
            "grand_total": str(order.grand_total),
            "placed_at": order.placed_at,
            "shipment": (
                {
                    "carrier": order.shipment.carrier,
                    "awb": order.shipment.awb,
                    "tracking_url": order.shipment.tracking_url,
                    "status": order.shipment.status,
                    "expected_delivery": order.shipment.expected_delivery,
                }
                if hasattr(order, "shipment")
                else None
            ),
            "history": [
                {"to_status": entry.to_status, "note": entry.note, "created_at": entry.created_at}
                for entry in order.history.all()
            ],
        }
        return Response({"success": True, "message": "OK", "data": data})
