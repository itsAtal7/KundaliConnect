import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ProductCard } from "@/components/ProductCard";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PriceTag } from "@/components/ui/PriceTag";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope, type ProductDetail } from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";
import { useCartStore } from "@/store/cart";
import { useAuthStore } from "@/store/auth";

const TABS: TranslationKey[] = [
  "product.tabDescription",
  "product.tabSignificance",
  "product.tabUsage",
  "product.tabShipping",
];

export function ProductPage() {
  const { t } = useI18n();
  const { slug = "" } = useParams();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [tab, setTab] = useState<TranslationKey>("product.tabDescription");
  const addItem = useCartStore((state) => state.addItem);
  const [adding, setAdding] = useState(false);
  const [cartMessage, setCartMessage] = useState<string | null>(null);
  const [reviewDraft, setReviewDraft] = useState({ rating: 5, title: "", body: "" });
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);

  const product = useQuery({
    queryKey: ["product", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<ProductDetail>>(`/products/${slug}/`);
      return response.data.data;
    },
  });

  const submitReview = useMutation({
    mutationFn: async () => {
      await api.post(`/products/${slug}/reviews/`, reviewDraft);
    },
    onSuccess: async () => {
      setReviewDraft({ rating: 5, title: "", body: "" });
      setReviewMessage("Thank you. Your review is awaiting moderation.");
      await queryClient.invalidateQueries({ queryKey: ["product", slug] });
    },
    onError: (error) => setReviewMessage(apiErrorMessage(error)),
  });

  if (product.isPending) {
    return (
      <div className="container-page">
        <LoadingState label={t("product.loading")} />
      </div>
    );
  }

  if (product.isError || !product.data) {
    return (
      <div className="container-page py-10">
        <ErrorState message={t("product.notFound")} />
        <div className="text-center">
          <Link to="/shop" className="text-sm text-burgundy underline">
            {t("product.backShop")}
          </Link>
        </div>
      </div>
    );
  }

  const item = product.data;
  const primary = item.images.find((image) => image.is_primary) ?? item.images[0];
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: item.name,
    description: item.short_description || item.description,
    sku: item.sku,
    image: item.images.map((image) => image.image_url),
    offers: {
      "@type": "Offer",
      price: item.effective_price,
      priceCurrency: "INR",
      availability:
        item.stock_status === "in_stock"
          ? "https://schema.org/InStock"
          : "https://schema.org/OutOfStock",
    },
  };

  return (
    <div className="container-page py-10">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <nav aria-label="Breadcrumb" className="text-sm text-warm-grey">
        <Link to="/shop" className="hover:text-burgundy">
          {t("nav.shop")}
        </Link>
        <span className="mx-2">/</span>
        <Link to={`/shop?category=${item.category.slug}`} className="hover:text-burgundy">
          {item.category.name}
        </Link>
        <span className="mx-2">/</span>
        <span className="text-brown">{item.name}</span>
      </nav>

      <div className="mt-6 grid gap-10 lg:grid-cols-2">
        <div>
          <div className="aspect-square overflow-hidden rounded-lg border border-gold/50 bg-cream">
            {primary ? (
              <img
                src={primary.image_url}
                alt={primary.alt_text || item.name}
                className="h-full w-full object-contain"
              />
            ) : (
              <div className="flex h-full items-center justify-center font-serif text-6xl text-gold/60">
                ॐ
              </div>
            )}
          </div>
          {item.images.length > 1 ? (
            <div className="mt-3 grid grid-cols-4 gap-3">
              {item.images.map((image) => (
                <img
                  key={image.id}
                  src={image.image_url}
                  alt={image.alt_text || item.name}
                  className="aspect-square w-full rounded-md border border-soft-beige bg-cream object-contain"
                  loading="lazy"
                />
              ))}
            </div>
          ) : null}
        </div>

        <div>
          <div className="flex flex-wrap gap-2">
            {item.is_ujjain_special ? (
              <Badge tone="burgundy">{t("product.ujjainSpecial")}</Badge>
            ) : null}
            {item.is_featured ? <Badge>{t("product.featured")}</Badge> : null}
            <Badge tone={item.stock_status === "in_stock" ? "success" : "danger"}>
              {item.stock_status === "in_stock"
                ? t("product.inStock")
                : t("product.outOfStock")}
            </Badge>
          </div>

          <h1 className="mt-3 font-serif text-3xl">{item.name}</h1>
          <p className="mt-2 text-sm text-brown/80">{item.short_description}</p>

          <div className="mt-5">
            <PriceTag
              price={item.price}
              discountPrice={item.discount_price}
              effectivePrice={item.effective_price}
              size="lg"
            />
            <p className="mt-1 text-xs text-warm-grey">
              {t("product.priceNote")} {t("product.gst")} {item.gst_rate}%{" "}
              {t("product.included")}
            </p>
          </div>

          <dl className="mt-6 grid grid-cols-2 gap-4 text-sm">
            {item.material ? (
              <div>
                <dt className="text-warm-grey">{t("product.material")}</dt>
                <dd>{item.material}</dd>
              </div>
            ) : null}
            {item.size_text ? (
              <div>
                <dt className="text-warm-grey">{t("product.size")}</dt>
                <dd>{item.size_text}</dd>
              </div>
            ) : null}
            {item.weight_grams ? (
              <div>
                <dt className="text-warm-grey">{t("product.weight")}</dt>
                <dd>{item.weight_grams} g</dd>
              </div>
            ) : null}
            <div>
              <dt className="text-warm-grey">SKU</dt>
              <dd>{item.sku}</dd>
            </div>
          </dl>

          <Button
            className="mt-6 w-full sm:w-auto"
            disabled={adding || item.stock_status !== "in_stock"}
            onClick={() => {
              setAdding(true);
              setCartMessage(null);
              addItem(item.id)
                .then(() => setCartMessage(t("product.added")))
                .catch((error) => setCartMessage(apiErrorMessage(error)))
                .finally(() => setAdding(false));
            }}
          >
            {adding ? t("product.adding") : t("product.addToCart")}
          </Button>
          {cartMessage ? (
            <p className="mt-2 text-xs text-burgundy">
              {cartMessage}{" "}
              <Link to="/cart" className="underline">
                {t("product.viewCart")}
              </Link>
            </p>
          ) : (
            <p className="mt-2 text-xs text-warm-grey">{t("product.shippingNote")}</p>
          )}
        </div>
      </div>

      <section className="mt-12">
        <div className="flex flex-wrap gap-2 border-b border-soft-beige" role="tablist">
          {TABS.map((label) => (
            <button
              key={label}
              type="button"
              role="tab"
              aria-selected={tab === label}
              onClick={() => setTab(label)}
              className={
                tab === label
                  ? "border-b-2 border-gold px-4 py-2 text-sm font-medium text-maroon"
                  : "px-4 py-2 text-sm text-warm-grey hover:text-burgundy"
              }
            >
              {t(label)}
            </button>
          ))}
        </div>

        <div className="prose-sm mt-5 max-w-3xl text-sm leading-relaxed text-brown/90">
          {tab === "product.tabDescription" ? (
            <p>{item.description || item.short_description}</p>
          ) : null}
          {tab === "product.tabSignificance" ? (
            <p>{item.traditional_significance || t("product.significanceFallback")}</p>
          ) : null}
          {tab === "product.tabUsage" ? (
            <div className="space-y-3">
              <p>{item.usage_instructions || t("product.usageFallback")}</p>
              {item.whats_included ? (
                <p>{t("product.whatsIncluded")}: {item.whats_included}</p>
              ) : null}
            </div>
          ) : null}
          {tab === "product.tabShipping" ? (
            <div className="space-y-3">
              <p>{t("product.shippingCopy")}</p>
              <p>{t("product.spiritualNote")}</p>
            </div>
          ) : null}
        </div>
      </section>

      <section className="mt-12 border-t border-soft-beige pt-8">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="font-serif text-2xl">{t("product.reviews")}</h2>
          {item.review_summary.rating_count > 0 ? (
            <p className="text-sm text-brown/80">
              {item.review_summary.rating_avg} {t("product.outOf5")} ·{" "}
              {item.review_summary.rating_count}{" "}
              {item.review_summary.rating_count === 1
                ? t("product.verifiedReview")
                : t("product.verifiedReviews")}
            </p>
          ) : null}
        </div>

        {item.reviews.length === 0 ? (
          <p className="mt-3 max-w-2xl text-sm text-warm-grey">{t("product.noReviews")}</p>
        ) : (
          <ul className="mt-5 space-y-5">
            {item.reviews.map((review) => (
              <li key={review.id} className="surface-card p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-maroon">
                    {"★".repeat(review.rating)}
                    <span className="text-gold/40">{"★".repeat(5 - review.rating)}</span>
                  </p>
                  <p className="text-xs text-warm-grey">
                    {review.reviewer_name}
                    {review.verified_purchase ? ` · ${t("product.verifiedPurchase")}` : ""}
                  </p>
                </div>
                {review.title ? (
                  <h3 className="mt-2 font-serif text-lg">{review.title}</h3>
                ) : null}
                <p className="mt-1 text-sm leading-relaxed text-brown/90">{review.body}</p>
                <p className="mt-2 text-xs text-warm-grey">
                  {new Date(review.created_at).toLocaleDateString("en-IN", {
                    dateStyle: "medium",
                  })}
                </p>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-4 text-xs text-warm-grey">{t("product.reviewNote")}</p>
        <div className="mt-6 max-w-2xl border-t border-soft-beige pt-5">
          <h3 className="font-serif text-xl">Write a review</h3>
          {user?.role === "CUSTOMER" ? (
            <form
              className="mt-4 space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                setReviewMessage(null);
                submitReview.mutate();
              }}
            >
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Rating</span>
                <select
                  value={reviewDraft.rating}
                  onChange={(event) =>
                    setReviewDraft({ ...reviewDraft, rating: Number(event.target.value) })
                  }
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                >
                  {[5, 4, 3, 2, 1].map((rating) => (
                    <option key={rating} value={rating}>
                      {rating} {rating === 1 ? "star" : "stars"}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Title (optional)</span>
                <input
                  maxLength={120}
                  value={reviewDraft.title}
                  onChange={(event) =>
                    setReviewDraft({ ...reviewDraft, title: event.target.value })
                  }
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Your review</span>
                <textarea
                  required
                  maxLength={2000}
                  rows={4}
                  value={reviewDraft.body}
                  onChange={(event) =>
                    setReviewDraft({ ...reviewDraft, body: event.target.value })
                  }
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <Button type="submit" disabled={submitReview.isPending}>
                {submitReview.isPending ? "Submitting…" : "Submit review"}
              </Button>
            </form>
          ) : (
            <p className="mt-2 text-sm text-warm-grey">
              {!user ? (
                <>
                  <Link to="/login" className="text-burgundy underline">
                    Log in as a customer
                  </Link>{" "}
                  to submit a review.
                </>
              ) : (
                "Only customer accounts can submit a review."
              )}
            </p>
          )}
          {reviewMessage ? (
            <p
              role={submitReview.isError ? "alert" : "status"}
              className="mt-3 text-sm text-burgundy"
            >
              {reviewMessage}
            </p>
          ) : null}
        </div>
      </section>

      {item.related.length > 0 ? (
        <section className="mt-14">
          <h2 className="font-serif text-2xl">{t("product.related")}</h2>
          <div className="mt-5 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {item.related.map((related) => (
              <ProductCard key={related.id} product={related} />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
