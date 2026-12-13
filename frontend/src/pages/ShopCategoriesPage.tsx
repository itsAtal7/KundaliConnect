import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type CategoryNode, type Envelope } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function ShopCategoriesPage() {
  const { t } = useI18n();
  const categories = useQuery({
    queryKey: ["categories", "shop", "tree"],
    queryFn: async () => {
      const response = await api.get<Envelope<CategoryNode[]>>("/categories/", {
        params: { tree: "true" },
      });
      return response.data.data;
    },
  });

  return (
    <div className="container-page py-10">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("nav.shop")}</p>
        <h1 className="mt-2 font-serif text-3xl sm:text-4xl">Shop by category</h1>
        <p className="mt-3 text-sm text-brown/80">
          Browse sacred products by category.
        </p>
      </header>

      {categories.isPending ? <LoadingState label="Loading product categories…" /> : null}
      {categories.isError ? (
        <ErrorState
          message="Product categories could not be loaded."
          onRetry={() => categories.refetch()}
        />
      ) : null}

      <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {(categories.data ?? []).map((category) => (
          <article key={category.id} className="surface-card p-5">
            <Link
              to={`/shop?category=${encodeURIComponent(category.slug)}`}
              className="font-serif text-xl text-brown hover:text-burgundy"
            >
              {category.name}
            </Link>
            {category.description ? (
              <p className="mt-2 text-sm text-brown/80">{category.description}</p>
            ) : null}
            {category.children.length > 0 ? (
              <ul className="mt-4 flex flex-wrap gap-2 border-t border-soft-beige pt-3">
                {category.children.map((child) => (
                  <li key={child.id}>
                    <Link
                      to={`/shop?category=${encodeURIComponent(child.slug)}`}
                      className="rounded-full border border-soft-beige px-3 py-1 text-xs text-brown hover:border-gold hover:text-burgundy"
                    >
                      {child.name}
                    </Link>
                  </li>
                ))}
              </ul>
            ) : null}
          </article>
        ))}
      </div>
    </div>
  );
}
