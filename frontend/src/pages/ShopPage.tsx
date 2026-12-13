import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { ProductCard } from "@/components/ProductCard";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Category, type Envelope, type ProductSummary } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface Filters {
  category: string;
  q: string;
  ordering: string;
  inStock: boolean;
}

const DEFAULT_FILTERS: Filters = { category: "", q: "", ordering: "", inStock: false };

export function ShopPage() {
  const { t } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();
  const categoryFromUrl = searchParams.get("category") ?? "";
  const [draft, setDraft] = useState<Filters>({ ...DEFAULT_FILTERS, category: categoryFromUrl });
  const [filters, setFilters] = useState<Filters>({ ...DEFAULT_FILTERS, category: categoryFromUrl });
  const [page, setPage] = useState(1);

  useEffect(() => {
    setDraft((current) => ({ ...current, category: categoryFromUrl }));
    setFilters((current) => ({ ...current, category: categoryFromUrl }));
    setPage(1);
  }, [categoryFromUrl]);

  const categories = useQuery({
    queryKey: ["categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<Category[]>>("/categories/", {
        params: { page_size: 100 },
      });
      return response.data.data;
    },
  });

  const products = useQuery({
    queryKey: ["products", "shop", filters, page],
    queryFn: async () => {
      const params: Record<string, string | number> = { page, page_size: 12 };
      if (filters.category) params.category = filters.category;
      if (filters.q) params.q = filters.q;
      if (filters.ordering) params.ordering = filters.ordering;
      if (filters.inStock) params.in_stock = "true";
      const response = await api.get<Envelope<ProductSummary[]>>("/products/", { params });
      return { items: response.data.data, meta: response.data.meta };
    },
  });

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters(draft);
    setSearchParams(draft.category ? { category: draft.category } : {});
  }

  const meta = products.data?.meta;

  return (
    <div className="container-page py-10">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("shop.badge")}</p>
        <h1 className="mt-2 font-serif text-3xl sm:text-4xl">{t("shop.title")}</h1>
        <p className="mt-3 text-sm text-brown/80">{t("shop.intro")}</p>
        <Link
          to="/shop/categories"
          className="mt-3 inline-block text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
        >
          Browse product categories
        </Link>
      </header>

      <form
        onSubmit={applyFilters}
        className="surface-card mt-6 grid gap-4 p-4 md:grid-cols-[1fr_1.4fr_auto_auto]"
        aria-label="Filter products"
      >
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("shop.category")}</span>
          <select
            value={draft.category}
            onChange={(event) => setDraft({ ...draft, category: event.target.value })}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          >
            <option value="">{t("astrologers.allCategories")}</option>
            {(categories.data ?? []).map((category) => (
              <option key={category.id} value={category.slug}>
                {category.name}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("shop.search")}</span>
          <input
            type="search"
            value={draft.q}
            onChange={(event) => setDraft({ ...draft, q: event.target.value })}
            placeholder={t("shop.searchPlaceholder")}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("shop.sort")}</span>
          <select
            value={draft.ordering}
            onChange={(event) => setDraft({ ...draft, ordering: event.target.value })}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          >
            <option value="">{t("shop.newest")}</option>
            <option value="price">{t("shop.priceLow")}</option>
            <option value="-price">{t("shop.priceHigh")}</option>
            <option value="name">{t("shop.name")}</option>
          </select>
        </label>

        <div className="flex items-end gap-3">
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input
              type="checkbox"
              checked={draft.inStock}
              onChange={(event) => setDraft({ ...draft, inStock: event.target.checked })}
              className="h-4 w-4 rounded border-soft-beige accent-burgundy"
            />
            {t("shop.inStock")}
          </label>
          <Button type="submit">{t("shop.apply")}</Button>
        </div>
      </form>

      {products.isPending ? <LoadingState label={t("shop.loading")} /> : null}
      {products.isError ? (
        <ErrorState message={t("shop.error")} onRetry={() => products.refetch()} />
      ) : null}

      {products.data && products.data.items.length === 0 ? (
        <EmptyState
          title={t("shop.emptyTitle")}
          hint={t("shop.emptyHint")}
        />
      ) : null}

      {products.data && products.data.items.length > 0 ? (
        <>
          <p className="mt-6 text-sm text-warm-grey">
            {meta ? `${meta.total_items} ${t("shop.products")}` : null}
          </p>
          <div className="mt-4 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {products.data.items.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </>
      ) : null}

      {meta && meta.total_pages > 1 ? (
        <nav className="mt-10 flex items-center justify-center gap-4" aria-label="Pagination">
          <Button
            variant="ghost"
            disabled={meta.page <= 1}
            onClick={() => setPage((value) => Math.max(1, value - 1))}
          >
            {t("shop.previous")}
          </Button>
          <span className="text-sm text-warm-grey">
            {t("shop.page")} {meta.page} {t("shop.of")} {meta.total_pages}
          </span>
          <Button
            variant="ghost"
            disabled={meta.page >= meta.total_pages}
            onClick={() => setPage((value) => value + 1)}
          >
            {t("shop.next")}
          </Button>
        </nav>
      ) : null}
    </div>
  );
}
