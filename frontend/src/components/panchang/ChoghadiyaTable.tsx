import { cn } from "@/lib/cn";
import type { ChoghadiyaSlot } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

function slotTone(slot: ChoghadiyaSlot) {
  if (slot.auspicious) return "border-emerald-600/40 bg-emerald-50";
  if (slot.neutral) return "border-gold/50 bg-cream/60";
  return "border-burgundy/20 bg-burgundy/5";
}

export function ChoghadiyaColumn({ title, slots }: { title: string; slots: ChoghadiyaSlot[] }) {
  const { language } = useI18n();
  return (
    <div>
      <h3 className="font-serif text-lg text-maroon">{title}</h3>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {slots.map((slot, index) => (
          <div key={`${slot.name}-${index}`} className={cn("rounded-md border px-3 py-2", slotTone(slot))}>
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm font-medium text-brown">
                {language === "hi" ? slot.name_hi : slot.name}
              </p>
              <span className="text-[10px] uppercase tracking-wide text-warm-grey">
                {language === "hi" ? slot.nature_hi : slot.nature}
              </span>
            </div>
            <p className="mt-0.5 tabular-nums text-xs text-maroon">
              {slot.start.time} – {slot.end.time}
              {slot.end.next_day ? " (+1)" : ""}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
