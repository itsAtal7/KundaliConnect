import { cn } from "@/lib/cn";
import type { TimingItem } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

export function TimingsList({
  items,
  tone,
  emptyLabel,
}: {
  items: TimingItem[];
  tone: "good" | "bad";
  emptyLabel: string;
}) {
  const { language } = useI18n();
  if (items.length === 0) {
    return <p className="text-sm text-warm-grey">{emptyLabel}</p>;
  }
  return (
    <ul className="divide-y divide-soft-beige/70">
      {items.map((item, index) => (
        <li key={`${item.key}-${index}`} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
          <div className="min-w-0">
            <p className="text-sm font-medium text-brown">
              <span
                className={cn(
                  "mr-2 inline-block h-2 w-2 rounded-full",
                  tone === "good" ? "bg-emerald-600" : "bg-burgundy",
                )}
                aria-hidden
              />
              {language === "hi" ? item.title_hi : item.title}
            </p>
            <p className="mt-0.5 text-xs text-warm-grey">
              {language === "hi" ? item.note_hi : item.note}
            </p>
          </div>
          <span className="tabular-nums whitespace-nowrap text-sm text-maroon">
            {item.start.time} – {item.end.time}
            {item.end.next_day ? " (+1)" : ""}
          </span>
        </li>
      ))}
    </ul>
  );
}
