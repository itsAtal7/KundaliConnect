import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { CitySelector } from "@/components/panchang/CitySelector";
import { Breadcrumbs, Section } from "@/components/panchang/PanchangUI";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { Button } from "@/components/ui/Button";
import { fetchCities, fetchMonthly, rememberCity, savedCity } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";
import { useSeo } from "@/lib/seo";

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function shiftMonth(value: string, delta: number): string {
  const [year, month] = value.split("-").map(Number);
  const date = new Date(year, (month || 1) - 1 + delta, 1);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function MonthlyPanchangPage() {
  const { t, language } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();

  const citySlug = searchParams.get("city") || savedCity();
  const monthValue = searchParams.get("month") || currentMonth();
  const [year, month] = monthValue.split("-").map(Number);

  const cities = useQuery({
    queryKey: ["panchang-cities"],
    queryFn: () => fetchCities(),
    staleTime: 60 * 60_000,
  });

  const monthly = useQuery({
    queryKey: ["panchang-monthly", citySlug, year, month],
    queryFn: () => fetchMonthly(citySlug, year, month),
    enabled: Number.isFinite(year) && Number.isFinite(month),
  });

  const city = (cities.data ?? []).find((item) => item.slug === citySlug);
  const cityName = city?.name ?? citySlug;
  const monthLabel = new Date(year, (month || 1) - 1, 1).toLocaleDateString(
    language === "hi" ? "hi-IN" : "en-IN",
    { month: "long", year: "numeric" },
  );

  const path = `/monthly-panchang?city=${citySlug}&month=${monthValue}`;
  const breadcrumbs = useMemo(
    () => [
      { name: t("nav.home"), path: "/" },
      { name: t("nav.panchang"), path: "/daily-panchang" },
      { name: t("monthly.title"), path: "/monthly-panchang" },
    ],
    [t],
  );
  useSeo({
    title: `${t("monthly.title")} ${monthLabel} — ${cityName} | Panchang`,
    description: `${t("monthly.intro")} ${cityName}, ${monthLabel}.`,
    path,
    breadcrumbs,
  });

  function changeMonth(value: string) {
    setSearchParams({ city: citySlug, month: value });
  }

  return (
    <div className="container-page py-10">
      <Breadcrumbs
        items={[
          { label: t("nav.home"), to: "/" },
          { label: t("nav.panchang"), to: "/daily-panchang" },
          { label: t("monthly.title") },
        ]}
      />
      <header className="mt-4">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("panchang.badge")}</p>
        <h1 className="mt-2 font-serif text-4xl text-maroon">{t("monthly.title")}</h1>
        <p className="mt-2 max-w-3xl text-sm text-brown/80">{t("monthly.intro")}</p>
      </header>

      <div className="mt-6 grid gap-4 rounded-lg border border-soft-beige bg-cream/60 p-4 sm:grid-cols-2">
        <CitySelector
          cities={cities.data ?? []}
          value={citySlug}
          onChange={(slug) => {
            rememberCity(slug);
            setSearchParams({ city: slug, month: monthValue });
          }}
        />
        <div className="flex flex-col gap-2">
          <span className="text-xs uppercase tracking-wide text-warm-grey">{t("monthly.month")}</span>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="ghost" onClick={() => changeMonth(shiftMonth(monthValue, -1))}>
              ←
            </Button>
            <input
              type="month"
              value={monthValue}
              min="1900-01"
              max="2100-12"
              onChange={(event) => event.target.value && changeMonth(event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
              aria-label={t("monthly.month")}
            />
            <Button variant="ghost" onClick={() => changeMonth(shiftMonth(monthValue, 1))}>
              →
            </Button>
          </div>
        </div>
      </div>

      {monthly.isPending ? <LoadingState label={t("monthly.loading")} /> : null}
      {monthly.isError ? (
        <ErrorState message={t("monthly.error")} onRetry={() => monthly.refetch()} />
      ) : null}

      {monthly.data ? (
        <div className="mt-6 space-y-6">
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
                  <th className="border border-soft-beige px-3 py-2">{t("monthly.date")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.tithi")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.nakshatra")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.yoga")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.sunrise")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.sunset")}</th>
                  <th className="border border-soft-beige px-3 py-2">{t("panchang.festivals")}</th>
                </tr>
              </thead>
              <tbody>
                {monthly.data.days.map((row) => (
                  <tr key={row.date} className="align-top odd:bg-white/60 even:bg-cream/30">
                    <td className="border border-soft-beige px-3 py-2">
                      <Link
                        to={`/daily-panchang/${citySlug}?date=${row.date}`}
                        className="font-medium text-burgundy underline"
                      >
                        {new Date(`${row.date}T12:00:00`).getDate()}
                      </Link>
                      <span className="ml-2 text-xs text-warm-grey">
                        {language === "hi" ? row.weekday_hi : row.weekday}
                      </span>
                    </td>
                    <td className="border border-soft-beige px-3 py-2">
                      {language === "hi" ? row.tithi_hi : row.tithi}
                      <span className="block text-xs text-warm-grey">
                        {row.paksha === "SHUKLA" ? t("panchang.shukla") : t("panchang.krishna")}
                      </span>
                    </td>
                    <td className="border border-soft-beige px-3 py-2">
                      {language === "hi" ? row.nakshatra_hi : row.nakshatra}
                    </td>
                    <td className="border border-soft-beige px-3 py-2">{row.yoga}</td>
                    <td className="border border-soft-beige px-3 py-2 tabular-nums">{row.sunrise}</td>
                    <td className="border border-soft-beige px-3 py-2 tabular-nums">{row.sunset}</td>
                    <td className="border border-soft-beige px-3 py-2 text-xs text-burgundy">
                      {row.festivals.join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-3 md:hidden">
            {monthly.data.days.map((row) => (
              <Link
                key={row.date}
                to={`/daily-panchang/${citySlug}?date=${row.date}`}
                className="surface-card block p-4 text-sm"
              >
                <div className="flex items-center justify-between">
                  <p className="font-serif text-lg text-maroon">
                    {new Date(`${row.date}T12:00:00`).getDate()} {monthLabel}
                  </p>
                  <span className="text-xs text-warm-grey">{language === "hi" ? row.weekday_hi : row.weekday}</span>
                </div>
                <p className="mt-1 text-brown">
                  {language === "hi" ? row.tithi_hi : row.tithi} · {language === "hi" ? row.nakshatra_hi : row.nakshatra}
                </p>
                <p className="mt-1 tabular-nums text-xs text-warm-grey">
                  ↑ {row.sunrise} ↓ {row.sunset}
                </p>
                {row.festivals.length > 0 ? (
                  <p className="mt-1 text-xs text-burgundy">{row.festivals.join(", ")}</p>
                ) : null}
              </Link>
            ))}
          </div>

          <Section title={t("monthly.notesTitle")}>
            <p className="text-sm text-brown/80">{t("monthly.notesCopy")}</p>
            <div className="mt-3 flex flex-wrap gap-2 text-sm">
              <Link to={`/festivals?city=${citySlug}&year=${year}`} className="text-burgundy underline">
                {t("panchang.festivalsLink")}
              </Link>
              <Link to={`/daily-panchang/${citySlug}`} className="text-burgundy underline">
                {t("panchang.title")}
              </Link>
            </div>
          </Section>
        </div>
      ) : null}
    </div>
  );
}
