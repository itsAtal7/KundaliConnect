import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { ChoghadiyaColumn } from "@/components/panchang/ChoghadiyaTable";
import { CitySelector } from "@/components/panchang/CitySelector";
import { DateNavigator } from "@/components/panchang/DateNavigator";
import { MoonPanel } from "@/components/panchang/MoonPanel";
import {
  Breadcrumbs,
  FestivalCard,
  InfoTile,
  Section,
} from "@/components/panchang/PanchangUI";
import { TimingsList } from "@/components/panchang/TimingsList";
import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  fetchCities,
  fetchDaily,
  formatMinutes,
  rememberCity,
  savedCity,
  todayISO,
  type PanchangDay,
  type PanchangElement,
} from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";
import { useSeo } from "@/lib/seo";

function elementValue(element: PanchangElement, language: string, t: (key: "panchang.pada") => string) {
  const name = language === "hi" ? element.name_hi : element.name;
  if (element.pada) return `${name} · ${t("panchang.pada")} ${element.pada}`;
  if (element.paksha_name) return `${name} (${language === "hi" ? element.paksha_name_hi : element.paksha_name})`;
  return name;
}

function ElementCard({
  label,
  element,
  extra,
}: {
  label: string;
  element: PanchangElement;
  extra?: string;
}) {
  const { language, t } = useI18n();
  return (
    <div className="surface-card flex flex-col p-4">
      <p className="text-xs uppercase tracking-wide text-warm-grey">{label}</p>
      <p className="mt-1 font-serif text-xl text-maroon">{elementValue(element, language, t)}</p>
      {extra ? <p className="text-xs text-warm-grey">{extra}</p> : null}
      <div className="mt-auto pt-3 text-sm">
        <p className="text-xs text-warm-grey">{t("panchang.endsAt")}</p>
        <p className="tabular-nums text-brown">{element.end.time}{element.end.next_day ? " (+1)" : ""}</p>
        <p className="mt-1 text-[11px] text-warm-grey">
          {t("panchang.started")} {element.start.time}
          {element.start.previous_day ? " (−1 day)" : element.start.next_day ? " (+1)" : ""}
        </p>
      </div>
    </div>
  );
}

export function DailyPanchangPage() {
  const { t, language } = useI18n();
  const params = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const citySlug = params.citySlug || savedCity();
  const date = searchParams.get("date") || todayISO();

  const cities = useQuery({
    queryKey: ["panchang-cities"],
    queryFn: () => fetchCities(),
    staleTime: 60 * 60_000,
  });

  const day = useQuery({
    queryKey: ["panchang-day", citySlug, date],
    queryFn: () => fetchDaily(citySlug, date),
    retry: 1,
  });

  const city = useMemo(
    () => (cities.data ?? []).find((item) => item.slug === citySlug) ?? day.data?.city,
    [cities.data, citySlug, day.data],
  );

  useEffect(() => {
    rememberCity(citySlug);
  }, [citySlug]);

  function changeCity(slug: string) {
    rememberCity(slug);
    navigate(`/daily-panchang/${slug}?date=${date}`);
  }

  function changeDate(value: string) {
    setSearchParams({ date: value });
  }

  const cityName = city?.name ?? citySlug;
  const dateLabel = new Date(`${date}T12:00:00`).toLocaleDateString(
    language === "hi" ? "hi-IN" : "en-IN",
    { weekday: "long", day: "numeric", month: "long", year: "numeric" },
  );

  const title = `${t("panchang.title")}, ${cityName} — ${dateLabel}`;
  const description = day.data
    ? `${t("panchang.tithi")}: ${language === "hi" ? day.data.panchang.tithi.name_hi : day.data.panchang.tithi.name}, ${
        language === "hi" ? day.data.panchang.nakshatra.name_hi : day.data.panchang.nakshatra.name
      }. ${t("panchang.sunrise")} ${day.data.sun.sunrise.time}, ${t("panchang.sunset")} ${day.data.sun.sunset.time}. ${
        language === "hi" ? day.data.hindu_calendar.hindu_month_hi : day.data.hindu_calendar.hindu_month
      } ${day.data.hindu_calendar.vikram_samvat}.`
    : t("panchang.intro");

  const breadcrumbs = useMemo(
    () => [
      { name: t("nav.home"), path: "/" },
      { name: t("nav.panchang"), path: "/daily-panchang" },
      { name: `${t("panchang.title")} ${cityName}`, path: `/daily-panchang/${citySlug}` },
    ],
    [t, cityName, citySlug],
  );

  const jsonLd = useMemo(
    () => ({
      "@context": "https://schema.org",
      "@type": "WebPage",
      name: title,
      description,
      about: {
        "@type": "Thing",
        name: "Hindu Panchang",
      },
      spatialCoverage: { "@type": "Place", name: `${cityName}, India` },
    }),
    [title, description, cityName],
  );

  useSeo({
    title: `${title} | Panchang`,
    description,
    path: `/daily-panchang/${citySlug}`,
    breadcrumbs,
    jsonLd,
  });

  return (
    <div className="container-page py-10">
      <Breadcrumbs
        items={[
          { label: t("nav.home"), to: "/" },
          { label: t("nav.panchang"), to: "/daily-panchang" },
          { label: cityName },
        ]}
      />

      <header className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("panchang.badge")}</p>
          <h1 className="mt-2 font-serif text-4xl text-maroon sm:text-5xl">{t("panchang.title")}</h1>
          <p className="mt-2 text-sm text-brown/80">
            {cityName}, {city?.state ?? t("panchang.india")} · {dateLabel}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <Link
            to={`/monthly-panchang?city=${citySlug}&month=${date.slice(0, 7)}`}
            className="rounded-md border border-gold/60 px-3 py-2 text-maroon hover:bg-cream"
          >
            {t("panchang.monthlyLink")}
          </Link>
          <Link
            to={`/festivals?city=${citySlug}&year=${date.slice(0, 4)}`}
            className="rounded-md border border-gold/60 px-3 py-2 text-maroon hover:bg-cream"
          >
            {t("panchang.festivalsLink")}
          </Link>
        </div>
      </header>

      <div className="mt-6 grid gap-4 rounded-lg border border-soft-beige bg-cream/60 p-4 sm:grid-cols-2">
        <CitySelector cities={cities.data ?? []} value={citySlug} onChange={changeCity} />
        <DateNavigator date={date} onChange={changeDate} />
      </div>

      {day.isPending ? <LoadingState label={t("panchang.loading")} /> : null}
      {day.isError ? (
        <ErrorState message={t("panchang.error")} onRetry={() => day.refetch()} />
      ) : null}

      {day.data ? <PanchangBody day={day.data} /> : null}

      {(cities.data ?? []).length > 0 ? (
        <section className="mt-10">
          <h2 className="font-serif text-2xl text-maroon">{t("panchang.otherCities")}</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {(cities.data ?? [])
              .filter((item) => item.is_popular && item.slug !== citySlug)
              .map((item) => (
                <Link
                  key={item.slug}
                  to={`/daily-panchang/${item.slug}`}
                  className="rounded-full border border-soft-beige bg-white/70 px-3 py-1.5 text-sm text-brown hover:border-gold hover:text-burgundy"
                >
                  {item.name}
                </Link>
              ))}
          </div>
        </section>
      ) : null}

      <section className="mt-8 grid gap-4 text-sm text-brown/80 md:grid-cols-3">
        <div className="surface-card p-5">
          <h2 className="font-serif text-xl text-maroon">{t("panchang.methodTitle")}</h2>
          <p className="mt-2">{t("panchang.methodCopy")}</p>
        </div>
        <div className="surface-card p-5">
          <h2 className="font-serif text-xl text-maroon">{t("panchang.locationTitle")}</h2>
          <p className="mt-2">{t("panchang.locationCopy")}</p>
        </div>
        <div className="surface-card p-5">
          <h2 className="font-serif text-xl text-maroon">{t("panchang.traditionTitle")}</h2>
          <p className="mt-2">{t("panchang.traditionCopy")}</p>
        </div>
      </section>
    </div>
  );
}

function PanchangBody({ day }: { day: PanchangDay }) {
  const { t, language } = useI18n();
  const calendar = day.hindu_calendar;
  const panchang = day.panchang;

  const monthValue = language === "hi" ? calendar.hindu_month_hi : calendar.hindu_month;
  const paksha = language === "hi" ? calendar.paksha_name_hi : calendar.paksha_name;

  return (
    <div className="mt-6 space-y-6">
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <InfoTile
          label={t("panchang.sunrise")}
          value={day.sun.sunrise.time}
          hint={t("panchang.localTime")}
          tone="gold"
        />
        <InfoTile label={t("panchang.sunset")} value={day.sun.sunset.time} hint={t("panchang.localTime")} tone="gold" />
        <InfoTile
          label={t("panchang.moonrise")}
          value={day.sun.moonrise?.time ?? "—"}
          hint={day.sun.moonrise ? t("panchang.localTime") : t("panchang.noMoonrise")}
        />
        <InfoTile
          label={t("panchang.moonset")}
          value={day.sun.moonset?.time ?? "—"}
          hint={day.sun.moonset ? t("panchang.localTime") : t("panchang.noMoonset")}
        />
        <InfoTile
          label={t("panchang.dayDuration")}
          value={formatMinutes(day.sun.day_duration_minutes)}
          hint={`${t("panchang.solarNoon")} ${day.sun.solar_noon.time}`}
        />
        <InfoTile
          label={t("panchang.nightDuration")}
          value={formatMinutes(day.sun.night_duration_minutes)}
          hint={`${t("panchang.nextSunrise")} ${day.sun.next_sunrise.time}`}
        />
        <InfoTile label={t("panchang.moonPhase")} value={language === "hi" ? day.moon.phase_hi : day.moon.phase} />
        <InfoTile
          label={t("panchang.moonRashi")}
          value={language === "hi" ? day.moon.rashi.name_hi : day.moon.rashi.name}
          hint={day.moon.rashi.english}
        />
      </section>

      <Section title={t("panchang.basicTitle")} subtitle={t("panchang.basicSubtitle")}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <ElementCard
            label={t("panchang.tithi")}
            element={panchang.tithi}
            extra={language === "hi" ? panchang.tithi.paksha_name_hi : panchang.tithi.paksha_name}
          />
          <ElementCard
            label={t("panchang.nakshatra")}
            element={panchang.nakshatra}
            extra={`${t("panchang.lord")}: ${
              language === "hi" ? panchang.nakshatra.lord_hi || panchang.nakshatra.lord : panchang.nakshatra.lord
            }`}
          />
          <ElementCard label={t("panchang.yoga")} element={panchang.yoga} />
          <ElementCard label={t("panchang.karana")} element={panchang.karana} />
          <div className="surface-card flex flex-col p-4">
            <p className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.vara")}</p>
            <p className="mt-1 font-serif text-xl text-maroon">
              {language === "hi" ? panchang.vara.english_hi : panchang.vara.english}
            </p>
            <p className="text-xs text-warm-grey">
              {language === "hi" ? panchang.vara.name_hi : panchang.vara.name} · {t("panchang.lord")}:{" "}
              {language === "hi" ? panchang.vara.lord_hi : panchang.vara.lord}
            </p>
            <p className="mt-auto pt-3 text-[11px] text-warm-grey">
              {t("panchang.dayBegins")} {day.sun.sunrise.time}
            </p>
          </div>
        </div>
        <p className="mt-4 text-xs text-warm-grey">
          {t("panchang.nextTithi")}: {language === "hi" ? panchang.tithi.next_name_hi : panchang.tithi.next_name} ·{" "}
          {t("panchang.nextNakshatra")}: {language === "hi" ? panchang.nakshatra.next_name_hi : panchang.nakshatra.next_name}
        </p>
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title={t("panchang.auspicious")} subtitle={t("panchang.auspiciousSubtitle")}>
          <TimingsList items={day.auspicious} tone="good" emptyLabel={t("panchang.noTimings")} />
        </Section>
        <Section title={t("panchang.inauspicious")} subtitle={t("panchang.inauspiciousSubtitle")}>
          <TimingsList items={day.inauspicious} tone="bad" emptyLabel={t("panchang.noTimings")} />
        </Section>
      </div>

      <Section title={t("panchang.calendar")} subtitle={t("panchang.calendarSubtitle")}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <InfoTile label={t("panchang.vikram")} value={calendar.vikram_samvat} />
          <InfoTile label={t("panchang.shaka")} value={calendar.shaka_samvat} />
          <InfoTile label={t("panchang.hinduMonth")} value={monthValue} hint={paksha} />
          <InfoTile label={t("panchang.amantaMonth")} value={language === "hi" ? calendar.amanta_month_hi : calendar.amanta_month} />
          <InfoTile
            label={t("panchang.purnimantaMonth")}
            value={language === "hi" ? calendar.purnimanta_month_hi : calendar.purnimanta_month}
          />
          <InfoTile label={t("panchang.paksha")} value={paksha} />
          <InfoTile
            label={t("panchang.ritu")}
            value={language === "hi" ? calendar.ritu.name_hi : calendar.ritu.name}
            hint={language === "hi" ? undefined : calendar.ritu.english}
          />
          <InfoTile label={t("panchang.ayana")} value={language === "hi" ? calendar.ayana.name_hi : calendar.ayana.name} />
        </div>
      </Section>

      <Section title={t("panchang.choghadiya")} subtitle={t("panchang.choghadiyaSubtitle")}>
        <div className="grid gap-6 lg:grid-cols-2">
          <ChoghadiyaColumn title={t("panchang.choghadiyaDay")} slots={day.choghadiya.day} />
          <ChoghadiyaColumn title={t("panchang.choghadiyaNight")} slots={day.choghadiya.night} />
        </div>
      </Section>

      <Section title={t("panchang.moon")} subtitle={t("panchang.moonSubtitle")}>
        <MoonPanel day={day} />
      </Section>

      <Section title={t("panchang.festivals")} subtitle={t("panchang.festivalsSubtitle")}>
        {day.festivals.length === 0 ? (
          <p className="text-sm text-warm-grey">{t("panchang.noFestivals")}</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {day.festivals.map((festival) => (
              <FestivalCard key={festival.id} festival={festival} />
            ))}
          </div>
        )}
        {day.upcoming_festivals.length > 0 ? (
          <div className="mt-6">
            <h3 className="font-serif text-lg text-maroon">{t("panchang.upcoming")}</h3>
            <ul className="mt-2 divide-y divide-soft-beige/70 text-sm">
              {day.upcoming_festivals.map((festival) => (
                <li key={`${festival.slug}-${festival.date}`} className="flex flex-wrap justify-between gap-2 py-2">
                  <span className="text-brown">{language === "hi" ? festival.name_hi : festival.name}</span>
                  <Link
                    to={`/daily-panchang/${day.city.slug}?date=${festival.date}`}
                    className="tabular-nums text-burgundy underline"
                  >
                    {new Date(`${festival.date}T12:00:00`).toLocaleDateString(language === "hi" ? "hi-IN" : "en-IN", {
                      day: "numeric",
                      month: "short",
                    })}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </Section>

      <p className="text-xs leading-relaxed text-warm-grey">
        {t("panchang.note")} {t("panchang.ayanamsaNote")} {day.ayanamsa} (
        {day.ayanamsa_value.toFixed(4)}°).
      </p>
    </div>
  );
}
