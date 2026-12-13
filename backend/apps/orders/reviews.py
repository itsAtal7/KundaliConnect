"""Customer review submission, moderation, and approved-rating aggregates."""
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.common.exceptions import Conflict, NotFound, PermissionDenied

from apps.astrologers.models import AstrologerProfile

from .models import AstrologerReview, Order, ProductReview

STARS = Decimal("0.01")


def mask_reviewer(name: str | None) -> str:
    """Show a first name and a last initial only."""
    parts = [part for part in (name or "").strip().split() if part]
    if not parts:
        return "Verified buyer"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def recalculate_product_rating(product) -> None:
    stats = product.reviews.filter(status=ProductReview.Status.APPROVED).aggregate(
        average=Avg("rating"), total=Count("id")
    )
    average = stats["average"]
    product.rating_avg = (
        Decimal(str(average)).quantize(STARS, rounding=ROUND_HALF_UP)
        if average is not None
        else None
    )
    product.rating_count = stats["total"] or 0
    product.save(update_fields=["rating_avg", "rating_count", "updated_at"])


def submit_review(
    user, product, *, order_item_id=None, rating: int, title: str, body: str
):
    from .models import OrderItem

    item = None
    if order_item_id:
        item = (
            OrderItem.objects.select_related("order", "product")
            .filter(pk=order_item_id, product=product)
            .first()
        )
        if item is None or item.order.customer_id != getattr(user, "id", None):
            raise NotFound("This order item does not match the product.")
        if item.order.status != Order.Status.DELIVERED:
            raise Conflict(
                "You can review a product after the order is delivered.",
                code="REVIEW_NOT_ALLOWED",
            )

    if ProductReview.objects.filter(product=product, user=user).exists():
        raise Conflict("You already reviewed this product.", code="REVIEW_EXISTS")

    with transaction.atomic():
        review = ProductReview.objects.create(
            product=product,
            user=user,
            order_item=item,
            rating=rating,
            title=title,
            body=body,
            status=ProductReview.Status.PENDING,
        )
    audit_record(
        actor=user,
        action="review.submit",
        entity_type="product_review",
        entity_id=str(review.id),
        after={"product": str(product.id), "rating": rating},
    )
    return review


def recalculate_astrologer_rating(astrologer: AstrologerProfile) -> None:
    stats = astrologer.reviews.filter(
        status=AstrologerReview.Status.APPROVED
    ).aggregate(average=Avg("rating"), total=Count("id"))
    average = stats["average"]
    astrologer.rating_avg = (
        Decimal(str(average)).quantize(STARS, rounding=ROUND_HALF_UP)
        if average is not None
        else None
    )
    astrologer.rating_count = stats["total"] or 0
    astrologer.save(update_fields=["rating_avg", "rating_count", "updated_at"])


def submit_astrologer_review(
    user, astrologer, *, rating: int, title: str, body: str
) -> AstrologerReview:
    if AstrologerReview.objects.filter(astrologer=astrologer, user=user).exists():
        raise Conflict("You already reviewed this astrologer.", code="REVIEW_EXISTS")

    try:
        with transaction.atomic():
            review = AstrologerReview.objects.create(
                astrologer=astrologer,
                user=user,
                rating=rating,
                title=title,
                body=body,
            )
    except IntegrityError as exc:
        raise Conflict(
            "You already reviewed this astrologer.", code="REVIEW_EXISTS"
        ) from exc

    audit_record(
        actor=user,
        action="review.submit",
        entity_type="astrologer_review",
        entity_id=str(review.id),
        after={"astrologer": str(astrologer.id), "rating": rating},
    )
    _notify_astrologer_of_review(review, astrologer, user)
    return review


def _notify_astrologer_of_review(review, astrologer, customer) -> None:
    """Tell the astrologer that a customer sent a review."""
    from apps.notifications.services import notify

    customer_name = mask_reviewer(getattr(customer, "full_name", ""))
    notify(
        astrologer.user,
        type="review.received",
        title=f"New {review.rating}-star review",
        body=(
            f"{customer_name} reviewed you with {review.rating} out of 5 stars. "
            "The review is waiting for approval."
        ),
        data={
            "review_id": str(review.id),
            "astrologer_id": str(astrologer.id),
            "astrologer_slug": astrologer.slug,
            "rating": review.rating,
            "status": review.status,
        },
        transactional=False,
    )


def moderate_review(review, *, actor, status: str, note: str = "") -> ProductReview:
    if status not in {choice[0] for choice in ProductReview.Status.choices}:
        raise NotFound("Unknown review status.")
    if status == ProductReview.Status.PENDING:
        raise PermissionDenied("Choose approve or reject.")

    with transaction.atomic():
        review = ProductReview.objects.select_for_update().get(pk=review.pk)
        review.status = status
        review.moderator_note = note
        review.moderated_by = actor
        review.moderated_at = timezone.now()
        review.save(
            update_fields=[
                "status",
                "moderator_note",
                "moderated_by",
                "moderated_at",
                "updated_at",
            ]
        )
        recalculate_product_rating(review.product)

    audit_record(
        actor=actor,
        action="review.moderate",
        entity_type="product_review",
        entity_id=str(review.id),
        after={"status": status, "note": note},
    )
    return review


def moderate_astrologer_review(
    review, *, actor, status: str, note: str = ""
) -> AstrologerReview:
    if status not in {choice[0] for choice in AstrologerReview.Status.choices}:
        raise NotFound("Unknown review status.")
    if status == AstrologerReview.Status.PENDING:
        raise PermissionDenied("Choose approve or reject.")

    with transaction.atomic():
        review = AstrologerReview.objects.select_for_update().get(pk=review.pk)
        review.status = status
        review.moderator_note = note
        review.moderated_by = actor
        review.moderated_at = timezone.now()
        review.save(
            update_fields=[
                "status",
                "moderator_note",
                "moderated_by",
                "moderated_at",
                "updated_at",
            ]
        )
        recalculate_astrologer_rating(review.astrologer)

    audit_record(
        actor=actor,
        action="review.moderate",
        entity_type="astrologer_review",
        entity_id=str(review.id),
        after={"status": status, "note": note},
    )
    return review
