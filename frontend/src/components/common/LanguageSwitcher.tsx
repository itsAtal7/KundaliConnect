import { useI18n, type Language } from "@/lib/i18n";
import { cn } from "@/lib/cn";

const OPTIONS: { value: Language; short: string }[] = [
  { value: "en", short: "EN" },
  { value: "hi", short: "हिं" },
];

/** Two-state language control. The choice is saved in the browser. */
export function LanguageSwitcher({ tone = "light" }: { tone?: "light" | "dark" }) {
  const { language, setLanguage, t } = useI18n();

  return (
    <div
      role="group"
      aria-label={t("shell.language")}
      className={cn(
        "inline-flex items-center overflow-hidden rounded-md border text-[11px] font-medium",
        tone === "dark" ? "border-ivory/30" : "border-soft-beige",
      )}
    >
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => setLanguage(option.value)}
          aria-pressed={language === option.value}
          className={cn(
            "px-2 py-0.5 transition-colors",
            language === option.value
              ? tone === "dark"
                ? "bg-gold text-maroon"
                : "bg-burgundy text-ivory"
              : tone === "dark"
                ? "text-soft-beige hover:text-ivory"
                : "text-warm-grey hover:text-burgundy",
          )}
        >
          {option.short}
        </button>
      ))}
    </div>
  );
}
