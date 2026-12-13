import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";
import type { FestivalOccurrence, PanchangTime } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

export function Section({
  title,
  subtitle,
  action,
  children,
  className,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("surface-card p-5 sm:p-6", className)}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-serif text-2xl text-maroon">{title}</h2>
          {subtitle ? <p className="mt-1 text-sm text-warm-grey">{subtitle}</p> : null}
        </div>
        {action}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function TimeRange({
  start,
  end,
  className,
}: {
  start: PanchangTime;
  end: PanchangTime;
  className?: string;
}) {
  return (
    <span className={cn("tabular-nums", className)}>
      {start.time} – {end.time}
      {end.next_day ? <span className="ml-1 text-[10px] uppercase text-warm-grey">+1</span> : null}
    </span>
  );
}

export function InfoTile({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "default" | "gold" | "dark";
}) {
  return (
    <div
      className={cn(
        "rounded-lg border px-4 py-3",
        tone === "gold"
          ? "border-gold/50 bg-cream/70"
          : tone === "dark"
            ? "border-maroon bg-maroon text-ivory"
            : "border-soft-beige bg-white/70",
      )}
    >
      <p className={cn("text-xs uppercase tracking-wide", tone === "dark" ? "text-soft-beige" : "text-warm-grey")}>
        {label}
      </p>
      <p className={cn("mt-1 font-serif text-xl", tone === "dark" ? "text-ivory" : "text-brown")}>
        {value}
      </p>
      {hint ? (
        <p className={cn("mt-1 text-xs", tone === "dark" ? "text-soft-beige" : "text-warm-grey")}>{hint}</p>
      ) : null}
    </div>
  );
}

export function FestivalCard({ festival, showDate = false }: { festival: FestivalOccurrence; showDate?: boolean }) {
  const { language, t } = useI18n();
  const name = language === "hi" ? festival.name_hi : festival.name;
  const description = language === "hi" ? festival.description_hi : festival.description;
  return (
    <article className="rounded-lg border border-soft-beige bg-white/70 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={cn(
            "rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide",
            festival.is_vrat ? "bg-gold/25 text-maroon" : "bg-burgundy/10 text-burgundy",
          )}
        >
          {festival.is_vrat ? t("panchang.vrat") : t("panchang.festival")}
        </span>
        {festival.is_regional_for_city ? (
          <span className="rounded-full bg-soft-beige px-2 py-0.5 text-[10px] uppercase tracking-wide text-brown">
            {t("panchang.regional")}
          </span>
        ) : null}
        {showDate ? (
          <span className="text-xs text-warm-grey">
            {new Date(`${festival.date}T12:00:00`).toLocaleDateString(language === "hi" ? "hi-IN" : "en-IN", {
              day: "numeric",
              month: "short",
              year: "numeric",
            })}
          </span>
        ) : null}
      </div>
      <h3 className="mt-2 font-serif text-xl text-maroon">{name}</h3>
      <p className="mt-1 text-sm leading-relaxed text-brown/80">{description}</p>
      {festival.puja_timing ? (
        <p className="mt-2 text-xs text-warm-grey">
          {t("panchang.pujaTiming")}: <span className="tabular-nums text-brown">{festival.puja_timing.start_time} – {festival.puja_timing.end_time}</span>
          {festival.puja_timing.next_day ? " (+1)" : ""}
        </p>
      ) : null}
      {festival.regions.length > 0 ? (
        <p className="mt-1 text-xs text-warm-grey">
          {t("panchang.observedIn")}: {festival.regions.join(", ")}
        </p>
      ) : null}
    </article>
  );
}

export function Breadcrumbs({ items }: { items: { label: string; to?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1 text-xs text-warm-grey">
      {items.map((item, index) => (
        <span key={`${item.label}-${index}`} className="flex items-center gap-1">
          {index > 0 ? <span aria-hidden>›</span> : null}
          {item.to ? (
            <Link to={item.to} className="hover:text-burgundy">
              {item.label}
            </Link>
          ) : (
            <span className="text-brown">{item.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}
