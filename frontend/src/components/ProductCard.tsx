import { Link } from "react-router-dom";

import type { ProductSummary } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Badge } from "./ui/Badge";
import { PriceTag } from "./ui/PriceTag";

export function ProductCard({ product }: { product: ProductSummary }) {
  const { t } = useI18n();

  return (
    <article className="group flex h-full flex-col overflow-hidden rounded-lg border border-soft-beige bg-white/70 shadow-card">
      <Link
        to={`/shop/${product.slug}`}
        className="relative block aspect-square overflow-hidden bg-cream"
        aria-label={product.name}
      >
        {product.primary_image ? (
          <>
            <img
              src={product.primary_image}
              alt={product.name}
              loading="lazy"
              className="h-full w-full object-contain p-2 transition-transform duration-300 group-hover:scale-[1.02]"
            />
            {product.secondary_image ? (
              <img
                src={product.secondary_image}
                alt={`${product.name} — ${t("product.otherPhoto")}`}
                loading="lazy"
                className="absolute inset-0 h-full w-full object-contain p-2 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
              />
            ) : null}
          </>
        ) : (
          <div className="flex h-full items-center justify-center font-serif text-3xl text-gold/70">
            ॐ
          </div>
        )}
        {product.image_count > 1 ? (
          <span className="absolute bottom-3 right-3 rounded-full bg-brown/80 px-2 py-0.5 text-xs text-white">
            {product.image_count} {t("product.photos")}
          </span>
        ) : null}
        <div className="absolute left-3 top-3 flex flex-wrap gap-2">
          {product.is_ujjain_special ? (
            <Badge tone="burgundy">{t("product.ujjainSpecial")}</Badge>
          ) : null}
          {product.is_featured ? <Badge>{t("product.featured")}</Badge> : null}
        </div>
      </Link>

      <div className="flex flex-1 flex-col gap-1 p-4">
        <p className="text-xs uppercase tracking-wide text-warm-grey">{product.category.name}</p>
        <h3 className="font-serif text-lg leading-snug">
          <Link to={`/shop/${product.slug}`} className="hover:text-burgundy">
            {product.name}
          </Link>
        </h3>
        <div className="mt-auto pt-3">
          <PriceTag
            price={product.price}
            discountPrice={product.discount_price}
            effectivePrice={product.effective_price}
          />
          <p className="mt-1 text-xs">
            {product.stock_status === "in_stock" ? (
              <span className="text-emerald-700">{t("product.inStock")}</span>
            ) : (
              <span className="text-red-700">{t("product.outOfStock")}</span>
            )}
          </p>
        </div>
      </div>
    </article>
  );
}
