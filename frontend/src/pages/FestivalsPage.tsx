import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { CitySelector } from "@/components/panchang/CitySelector";
import { Breadcrumbs, FestivalCard } from "@/components/panchang/PanchangUI";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { Button } from "@/components/ui/Button";
import { fetchCities, fetchFestivals, rememberCity, savedCity } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";
import { useSeo } from "@/lib/seo";

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

const MONTHS_HI = [
  "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
  "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर",
];

export function FestivalsPage() {
  const { t, language } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();

  const citySlug = searchParams.get("city") || savedCity();
  const year = Number(searchParams.get("year")) || new Date().getFullYear();

  const cities = useQuery({
    queryKey: ["panchang-cities"],
    queryFn: () => fetchCities(),
    staleTime: 60 * 60_000,
  });

  const festivals = useQuery({
    queryKey: ["panchang-festivals", citySlug, year],
    queryFn: () => fetchFestivals(citySlug, year),
  });

  const cityName = (cities.data ?? []).find((item) => item.slug === citySlug)?.name ?? citySlug;

  const grouped = useMemo(() => {
    const rows = [...(festivals.data?.festivals ?? [])];
    rows.sort((a, b) => a.date.localeCompare(b.date));
    const map = new Map<number, typeof rows>();
    for (const row of rows) {
      const month = Number(row.date.slice(5, 7));
      const list = map.get(month) ?? [];
      list.push(row);
      map.set(month, list);
    }
    return [...map.entries()].sort((a, b) => a[0] - b[0]);
  }, [festivals.data]);

  const breadcrumbs = useMemo(
    () => [
      { name: t("nav.home"), path: "/" },
      { name: t("nav.panchang"), path: "/daily-panchang" },
      { name: t("festivals.title"), path: "/festivals" },
    ],
    [t],
  );

  useSeo({
    title: `${t("festivals.title")} ${year} — ${cityName} | Panchang`,
    description: `${t("festivals.intro")} ${cityName}, ${year}.`,
    path: `/festivals?city=${citySlug}&year=${year}`,
    breadcrumbs,
  });

  function update(next: Record<string, string>) {
    setSearchParams({ city: citySlug, year: String(year), ...next });
  }

  return (
    <div className="container-page py-10">
      <Breadcrumbs
        items={[
          { label: t("nav.home"), to: "/" },
          { label: t("nav.panchang"), to: "/daily-panchang" },
          { label: t("festivals.title") },
        ]}
      />
      <header className="mt-4">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("panchang.badge")}</p>
        <h1 className="mt-2 font-serif text-4xl text-maroon">{t("festivals.title")}</h1>
        <p className="mt-2 max-w-3xl text-sm text-brown/80">{t("festivals.intro")}</p>
      </header>

      <div className="mt-6 grid gap-4 rounded-lg border border-soft-beige bg-cream/60 p-4 sm:grid-cols-2">
        <CitySelector
          cities={cities.data ?? []}
          value={citySlug}
          onChange={(slug) => {
            rememberCity(slug);
            update({ city: slug });
          }}
        />
        <div className="flex flex-col gap-2">
          <span className="text-xs uppercase tracking-wide text-warm-grey">{t("festivals.year")}</span>
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={() => update({ year: String(year - 1) })}>
              ←
            </Button>
            <input
              type="number"
              value={year}
              min={1900}
              max={2100}
              onChange={(event) => {
                const next = Number(event.target.value);
                if (next >= 1900 && next <= 2100) update({ year: String(next) });
              }}
              className="w-28 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
              aria-label={t("festivals.year")}
            />
            <Button variant="ghost" onClick={() => update({ year: String(year + 1) })}>
              →
            </Button>
          </div>
        </div>
      </div>

      {festivals.isPending ? <LoadingState label={t("festivals.loading")} /> : null}
      {festivals.isError ? (
        <ErrorState message={t("festivals.error")} onRetry={() => festivals.refetch()} />
      ) : null}

      {festivals.data && grouped.length === 0 ? (
        <p className="mt-8 text-sm text-warm-grey">{t("festivals.empty")}</p>
      ) : null}

      <div className="mt-6 space-y-8">
        {grouped.map(([month, rows]) => (
          <section key={month}>
            <h2 className="font-serif text-2xl text-maroon">
              {language === "hi" ? MONTHS_HI[month - 1] : MONTHS[month - 1]} {year}
            </h2>
            <div className="mt-3 grid gap-3 md:grid-cols-2">
              {rows.map((festival) => (
                <div key={`${festival.slug}-${festival.date}`} className="space-y-1">
                  <Link
                    to={`/daily-panchang/${citySlug}?date=${festival.date}`}
                    className="text-xs font-medium text-burgundy underline"
                  >
                    {t("festivals.viewDay")}
                  </Link>
                  <FestivalCard festival={festival} showDate />
                </div>
              ))}
            </div>
          </section>
        ))}
      </div>

      <p className="mt-8 text-xs leading-relaxed text-warm-grey">{t("festivals.notes")}</p>
    </div>
  );
}
