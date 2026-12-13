import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import {
  api,
  type Envelope,
  type PoojaCategory,
  type PoojaServiceSummary,
} from "@/lib/api";

export function PoojaPage() {
  const { t } = useI18n();
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [ordering, setOrdering] = useState("sort_order");

  const categories = useQuery({
    queryKey: ["pooja-categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaCategory[]>>("/pooja-categories/");
      return response.data.data;
    },
  });

  const services = useQuery({
    queryKey: ["pooja-services", category, search, ordering],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaServiceSummary[]>>("/pooja-services/", {
        params: {
          category: category || undefined,
          q: search || undefined,
          ordering,
        },
      });
      return response.data.data;
    },
  });

  return (
    <div className="container-page py-12">
      <header className="max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("pooja.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("pooja.title")}</h1>
        <p className="mt-3 text-sm leading-relaxed text-brown/80">{t("pooja.intro")}</p>
        <p className="mt-3 rounded-md border border-gold/40 bg-cream px-4 py-3 text-xs text-brown/80">
          {t("pooja.disclaimer")}
        </p>
      </header>

      <section className="mt-8 rounded-lg border border-soft-beige bg-cream/60 p-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("pooja.category")}</span>
            <select
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            >
              <option value="">{t("pooja.allCategories")}</option>
              {(categories.data ?? []).map((item) => (
                <option key={item.id} value={item.slug}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("pooja.search")}</span>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("pooja.searchPlaceholder")}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("pooja.sortBy")}</span>
            <select
              value={ordering}
              onChange={(event) => setOrdering(event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            >
              <option value="sort_order">{t("pooja.recommended")}</option>
              <option value="price">{t("shop.priceLow")}</option>
              <option value="-price">{t("shop.priceHigh")}</option>
              <option value="name">{t("shop.name")}</option>
            </select>
          </label>
        </div>
      </section>

      {services.isPending ? <LoadingState label={t("pooja.loading")} /> : null}
      {services.isError ? (
        <ErrorState
          message={t("pooja.error")}
          onRetry={() => services.refetch()}
        />
      ) : null}

      {services.data && services.data.length === 0 ? (
        <p className="mt-8 text-sm text-warm-grey">{t("pooja.empty")}</p>
      ) : null}

      <div className="mt-8 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
        {(services.data ?? []).map((service) => (
          <article key={service.id} className="surface-card flex flex-col p-5">
            <p className="text-xs uppercase tracking-[0.2em] text-gold">
              {service.category.name}
            </p>
            <h2 className="mt-2 font-serif text-xl">{service.name}</h2>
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

      <section className="mt-10 rounded-lg border border-gold/40 bg-cream p-6 text-sm text-brown/80">
        <h2 className="font-serif text-xl text-maroon">{t("pooja.howTitle")}</h2>
        <ol className="mt-3 space-y-2">
          <li>{t("pooja.how1")}</li>
          <li>{t("pooja.how2")}</li>
          <li>{t("pooja.how3")}</li>
          <li>{t("pooja.how4")}</li>
        </ol>
      </section>

      <p className="mt-6 text-center text-xs text-warm-grey">
        {t("pooja.question")}{" "}
        <Link to="/contact?purpose=POOJA_ANUSHTHAN" className="text-burgundy underline">
          {t("pooja.talk")}
        </Link>
        .
      </p>
    </div>
  );
}
