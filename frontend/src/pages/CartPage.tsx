import { useEffect } from "react";
import { Link } from "react-router-dom";

import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useCartStore } from "@/store/cart";

export function CartPage() {
  const { t } = useI18n();
  const { cart, loading, fetchCart, updateItem, removeItem } = useCartStore();

  useEffect(() => {
    void fetchCart();
  }, [fetchCart]);

  if (loading && !cart) {
    return (
      <div className="container-page py-16">
        <LoadingState label={t("cart.loading")} />
      </div>
    );
  }

  const items = cart?.items ?? [];

  return (
    <div className="container-page py-12">
      <h1 className="font-serif text-3xl">{t("cart.title")}</h1>
      <p className="mt-2 text-sm text-brown/80">{t("cart.intro")}</p>

      {items.length === 0 ? (
        <div className="mt-8">
          <EmptyState
            title={t("cart.emptyTitle")}
            hint={t("cart.emptyHint")}
          />
          <div className="mt-4 text-center">
            <ButtonLink to="/shop">{t("cart.goShop")}</ButtonLink>
          </div>
        </div>
      ) : (
        <div className="mt-8 grid gap-8 lg:grid-cols-[1.6fr_1fr]">
          <div className="space-y-4">
            {items.map((item) => (
              <article key={item.id} className="surface-card flex gap-4 p-4">
                <div className="h-24 w-24 shrink-0 overflow-hidden rounded-md border border-soft-beige bg-cream">
                  {item.image_url ? (
                    <img
                      src={item.image_url}
                      alt={item.name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center font-serif text-3xl text-gold/60">
                      ॐ
                    </div>
                  )}
                </div>
                <div className="flex flex-1 flex-col">
                  <Link
                    to={`/shop/${item.slug}`}
                    className="font-serif text-lg hover:text-burgundy"
                  >
                    {item.name}
                  </Link>
                  <p className="mt-1 text-sm text-warm-grey">
                    {formatINR(item.unit_price)} {t("cart.each")}
                  </p>
                  {item.price_changed ? (
                    <p className="mt-1 text-xs text-burgundy">
                      {t("cart.priceChanged")}
                    </p>
                  ) : null}
                  {item.stock_warning ? (
                    <p className="mt-1 text-xs text-burgundy">
                      {t("cart.stockLeft").replace(
                        "{count}",
                        String(item.available_stock),
                      )}
                    </p>
                  ) : null}
                  <div className="mt-auto flex flex-wrap items-center gap-3 pt-3">
                    <div className="flex items-center rounded-md border border-soft-beige">
                      <button
                        type="button"
                        aria-label="Decrease quantity"
                        className="px-3 py-1 text-lg"
                        onClick={() => void updateItem(item.id, item.quantity - 1)}
                      >
                        −
                      </button>
                      <span className="min-w-8 text-center text-sm">{item.quantity}</span>
                      <button
                        type="button"
                        aria-label="Increase quantity"
                        className="px-3 py-1 text-lg"
                        disabled={item.quantity >= item.available_stock}
                        onClick={() => void updateItem(item.id, item.quantity + 1)}
                      >
                        +
                      </button>
                    </div>
                    <button
                      type="button"
                      className="text-sm text-warm-grey underline hover:text-burgundy"
                      onClick={() => void removeItem(item.id)}
                    >
                      {t("cart.remove")}
                    </button>
                    <span className="ml-auto font-medium text-maroon">
                      {formatINR(item.line_total)}
                    </span>
                  </div>
                </div>
              </article>
            ))}
          </div>

          <aside className="surface-card h-fit p-6">
            <h2 className="font-serif text-xl">{t("cart.summary")}</h2>
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between gap-2">
                <dt className="text-warm-grey">{t("cart.subtotal")}</dt>
                <dd>{formatINR(cart?.subtotal ?? "0")}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-warm-grey">{t("cart.platformFee")}</dt>
                <dd>{formatINR(cart?.platform_fee_total ?? "0")}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-warm-grey">{t("cart.shipping")}</dt>
                <dd>
                  {cart?.shipping_total === "0.00"
                    ? t("cart.free")
                    : formatINR(cart?.shipping_total ?? "0")}
                </dd>
              </div>
              <div className="flex justify-between gap-2 border-t border-soft-beige pt-2 font-medium text-maroon">
                <dt>{t("cart.total")}</dt>
                <dd>{formatINR(cart?.grand_total ?? "0")}</dd>
              </div>
            </dl>
            <p className="mt-2 text-xs text-warm-grey">{t("cart.gstNote")}</p>
            <ButtonLink to="/checkout" className="mt-5 w-full">
              {t("cart.checkout")}
            </ButtonLink>
            <Link
              to="/shop"
              className="mt-3 block text-center text-sm text-warm-grey underline hover:text-burgundy"
            >
              {t("cart.continue")}
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}
