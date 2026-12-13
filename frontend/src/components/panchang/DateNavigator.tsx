import { Button } from "@/components/ui/Button";
import { shiftDate, todayISO } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

export function DateNavigator({
  date,
  onChange,
  max = "2100-12-31",
  min = "1900-01-01",
}: {
  date: string;
  onChange: (value: string) => void;
  min?: string;
  max?: string;
}) {
  const { t } = useI18n();

  function set(value: string) {
    if (value < min || value > max) return;
    onChange(value);
  }

  return (
    <div className="flex flex-col gap-2">
      <span className="text-xs uppercase tracking-wide text-warm-grey">{t("panchang.date")}</span>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" onClick={() => set(shiftDate(date, -1))} aria-label={t("panchang.previousDay")}>
          ←
        </Button>
        <input
          type="date"
          value={date}
          min={min}
          max={max}
          onChange={(event) => set(event.target.value)}
          className="rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
          aria-label={t("panchang.date")}
        />
        <Button variant="ghost" onClick={() => set(shiftDate(date, 1))} aria-label={t("panchang.nextDay")}>
          →
        </Button>
        <Button variant="ghost" onClick={() => set(todayISO())}>
          {t("panchang.today")}
        </Button>
      </div>
    </div>
  );
}
