import type { PanchangDay } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

export function MoonPanel({ day }: { day: PanchangDay }) {
  const { language, t } = useI18n();
  const moon = day.moon;
  const phase = language === "hi" ? moon.phase_hi : moon.phase;
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div>
        <p className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.moonPhase")}</p>
        <p className="mt-1 font-serif text-2xl text-maroon">{phase}</p>
        <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-soft-beige">
          <div
            className="h-full rounded-full bg-gold"
            style={{ width: `${Math.max(0, Math.min(100, moon.illumination_percent))}%` }}
            role="img"
            aria-label={`${moon.illumination_percent}%`}
          />
        </div>
        <p className="mt-1 text-xs text-warm-grey">
          {t("panchang.illumination")}: {moon.illumination_percent}%
        </p>
      </div>
      <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.moonRashi")}</dt>
          <dd className="mt-0.5 text-brown">
            {language === "hi" ? moon.rashi.name_hi : moon.rashi.name}{" "}
            <span className="text-xs text-warm-grey">({moon.rashi.english})</span>
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.nakshatra")}</dt>
          <dd className="mt-0.5 text-brown">
            {language === "hi" ? moon.nakshatra.name_hi : moon.nakshatra.name} ·{" "}
            {t("panchang.pada")} {moon.nakshatra.pada}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.sunRashi")}</dt>
          <dd className="mt-0.5 text-brown">
            {language === "hi" ? moon.sun_rashi.name_hi : moon.sun_rashi.name}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.moonriseShort")}</dt>
          <dd className="mt-0.5 text-brown tabular-nums">{day.sun.moonrise?.time ?? "—"}</dd>
        </div>
      </dl>
    </div>
  );
}
