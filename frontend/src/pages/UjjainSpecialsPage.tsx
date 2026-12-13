import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { ProductCard } from "@/components/ProductCard";
import { ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { api, type Envelope, type PoojaServiceSummary, type ProductSummary } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function UjjainSpecialsPage() {
  const { t } = useI18n();
  const products = useQuery({
    queryKey: ["products", "ujjain-specials"],
    queryFn: async () => {
      const response = await api.get<Envelope<ProductSummary[]>>("/products/", {
        params: { is_ujjain_special: "true", page_size: 12 },
      });
      return response.data.data;
    },
  });

  const poojas = useQuery({
    queryKey: ["pooja-services", "ujjain-specials"],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaServiceSummary[]>>("/pooja-services/", {
        params: { is_ujjain_special: "true" },
      });
      return response.data.data;
    },
  });

  return (
    <div className="container-page py-12">
      <header className="max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("ujjain.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("ujjain.title")}</h1>
        <p className="mt-3 text-sm leading-relaxed text-brown/80">{t("ujjain.intro")}</p>
      </header>

      <section className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-serif text-2xl">{t("ujjain.productsTitle")}</h2>
          <Link to="/shop" className="text-sm text-burgundy underline">
            {t("ujjain.fullShop")}
          </Link>
        </div>
        {products.isPending ? <LoadingState label={t("ujjain.productsLoading")} /> : null}
        {products.isError ? (
          <ErrorState
            message={t("ujjain.productsError")}
            onRetry={() => products.refetch()}
          />
        ) : null}
        {products.data && products.data.length === 0 ? (
          <p className="mt-4 text-sm text-warm-grey">
            {t("ujjain.productsEmpty")}
          </p>
        ) : null}
        <div className="mt-4 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {(products.data ?? []).map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      </section>

      <section className="mt-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-serif text-2xl">{t("ujjain.poojaTitle")}</h2>
          <Link to="/pooja" className="text-sm text-burgundy underline">
            {t("ujjain.allPooja")}
          </Link>
        </div>
        {poojas.isPending ? <LoadingState label={t("ujjain.poojaLoading")} /> : null}
        {poojas.isError ? (
          <ErrorState
            message={t("ujjain.poojaError")}
            onRetry={() => poojas.refetch()}
          />
        ) : null}
        {poojas.data && poojas.data.length === 0 ? (
          <p className="mt-4 text-sm text-warm-grey">
            {t("ujjain.poojaEmpty")}
          </p>
        ) : null}
        <div className="mt-4 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {(poojas.data ?? []).map((service) => (
            <article key={service.id} className="surface-card flex flex-col p-5">
              <p className="text-xs uppercase tracking-[0.2em] text-gold">
                {service.category.name}
              </p>
              <h3 className="mt-2 font-serif text-xl">{service.name}</h3>
              <p className="mt-2 flex-1 text-sm text-brown/80">
                {service.duration_text || t("pooja.duration")}
                {service.performed_at ? ` · ${service.performed_at}` : null}
              </p>
              <p className="mt-4 text-xl font-medium text-maroon">
                {formatINR(service.effective_price)}
              </p>
              <p className="text-xs text-warm-grey">{t("pooja.platformFee")}</p>
              <ButtonLink to={`/pooja/${service.slug}`} className="mt-4">
                {t("pooja.viewDetails")}
              </ButtonLink>
            </article>
          ))}
        </div>
      </section>

      <p className="mt-10 rounded-md border border-gold/40 bg-cream px-4 py-3 text-xs text-brown/80">
        {t("ujjain.disclaimer")}
      </p>
    </div>
  );
}
