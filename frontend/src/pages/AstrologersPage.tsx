import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  type AstrologerSummary,
  type ConsultationCategory,
  type Envelope,
} from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";

const MODE_KEYS: Record<string, TranslationKey> = {
  VIDEO: "mode.video",
  PHONE: "mode.phone",
  REPORT: "mode.report",
};

function AstrologerCard({ astrologer }: { astrologer: AstrologerSummary }) {
  const { t } = useI18n();
  return (
    <article className="surface-card flex h-full flex-col p-6">
      <div className="flex items-start gap-4">
        {astrologer.photo_url ? (
          <img
            src={astrologer.photo_url}
            alt={astrologer.display_name}
            className="h-16 w-16 shrink-0 rounded-full border border-gold/40 object-cover"
          />
        ) : (
          <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full border border-gold/40 bg-cream font-serif text-2xl text-maroon">
            {astrologer.display_name.slice(0, 1)}
          </div>
        )}
        <div>
          <h2 className="font-serif text-xl">
            <Link to={`/astrologers/${astrologer.slug}`} className="hover:text-burgundy">
              {astrologer.display_name}
            </Link>
          </h2>
          <p className="text-sm text-warm-grey">
            {astrologer.experience_years} {t("astrologers.years")}
          </p>
        </div>
      </div>

      {astrologer.specialisations.length > 0 ? (
        <p className="mt-4 text-sm text-brown/80">
          {astrologer.specialisations.join(" · ")}
        </p>
      ) : null}

      <dl className="mt-4 space-y-2 text-xs text-warm-grey">
        <div>
          <dt className="inline">{t("astrologers.languages")}: </dt>
          <dd className="inline">{astrologer.languages.join(", ") || "—"}</dd>
        </div>
        <div>
          <dt className="inline">{t("astrologers.modes")}: </dt>
          <dd className="inline">
            {astrologer.consultation_modes
              .map((mode) => (MODE_KEYS[mode] ? t(MODE_KEYS[mode]) : mode))
              .join(", ")}
          </dd>
        </div>
        <div>
          <dt className="inline">{t("astrologers.reviews")}: </dt>
          <dd className="inline">
            {astrologer.rating_count > 0
              ? `${astrologer.rating_avg} · ${astrologer.rating_count}`
              : t("astrologers.noReviews")}
          </dd>
        </div>
      </dl>

      <div className="mt-auto pt-5">
        <Link
          to={`/astrologers/${astrologer.slug}`}
          className="inline-flex text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
        >
          {t("astrologers.view")}
        </Link>
      </div>
    </article>
  );
}

export function AstrologersPage() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const [category, setCategory] = useState(params.get("category") ?? "");
  const [mode, setMode] = useState(params.get("mode") ?? "");
  const [query, setQuery] = useState(params.get("q") ?? "");

  const categories = useQuery({
    queryKey: ["consultation-categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConsultationCategory[]>>(
        "/consultation-categories/",
      );
      return response.data.data;
    },
  });

  const directory = useQuery({
    queryKey: ["astrologers", params.toString()],
    queryFn: async () => {
      const response = await api.get<Envelope<AstrologerSummary[]>>("/astrologers/", {
        params: {
          category: params.get("category") || undefined,
          mode: params.get("mode") || undefined,
          q: params.get("q") || undefined,
        },
      });
      return { items: response.data.data, meta: response.data.meta };
    },
  });

  function apply(event: FormEvent) {
    event.preventDefault();
    const next = new URLSearchParams();
    if (category) next.set("category", category);
    if (mode) next.set("mode", mode);
    if (query.trim()) next.set("q", query.trim());
    setParams(next);
  }

  const items = directory.data?.items ?? [];

  return (
    <div className="container-page py-12">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("astrologers.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("astrologers.title")}</h1>
        <p className="mt-3 text-sm text-brown/80">{t("astrologers.intro")}</p>
      </header>

      <form
        onSubmit={apply}
        className="surface-card mt-6 grid gap-4 p-4 md:grid-cols-[1.2fr_1fr_1.2fr_auto]"
        aria-label="Filter astrologers"
      >
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("astrologers.category")}</span>
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          >
            <option value="">{t("astrologers.allCategories")}</option>
            {(categories.data ?? []).map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("astrologers.mode")}</span>
          <select
            value={mode}
            onChange={(event) => setMode(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          >
            <option value="">{t("astrologers.anyMode")}</option>
            <option value="VIDEO">{t("mode.video")}</option>
            <option value="PHONE">{t("mode.phone")}</option>
            <option value="REPORT">{t("mode.report")}</option>
          </select>
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">{t("astrologers.search")}</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("astrologers.placeholder")}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <div className="flex items-end">
          <Button type="submit">{t("astrologers.apply")}</Button>
        </div>
      </form>

      {directory.isPending ? <LoadingState label={t("astrologers.loading")} /> : null}
      {directory.isError ? (
        <ErrorState
          message={t("astrologers.error")}
          onRetry={() => directory.refetch()}
        />
      ) : null}

      {directory.data && items.length === 0 ? (
        <EmptyState
          title={t("astrologers.emptyTitle")}
          hint={t("astrologers.emptyHint")}
        />
      ) : null}

      {items.length > 0 ? (
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((astrologer) => (
            <AstrologerCard key={astrologer.id} astrologer={astrologer} />
          ))}
        </div>
      ) : null}
    </div>
  );
}
