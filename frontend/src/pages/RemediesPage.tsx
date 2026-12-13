import { ButtonLink } from "@/components/ui/Button";
import { useI18n, type TranslationKey } from "@/lib/i18n";

interface Concern {
  key: string;
  title: TranslationKey;
  understand: TranslationKey;
  consult: TranslationKey;
  remedy: TranslationKey;
}

const CONCERNS: Concern[] = [
  {
    key: "career",
    title: "remedies.c1Title",
    understand: "remedies.c1Understand",
    consult: "remedies.c1Consult",
    remedy: "remedies.c1Remedy",
  },
  {
    key: "marriage",
    title: "remedies.c2Title",
    understand: "remedies.c2Understand",
    consult: "remedies.c2Consult",
    remedy: "remedies.c2Remedy",
  },
  {
    key: "finance",
    title: "remedies.c3Title",
    understand: "remedies.c3Understand",
    consult: "remedies.c3Consult",
    remedy: "remedies.c3Remedy",
  },
  {
    key: "education",
    title: "remedies.c4Title",
    understand: "remedies.c4Understand",
    consult: "remedies.c4Consult",
    remedy: "remedies.c4Remedy",
  },
  {
    key: "peace",
    title: "remedies.c5Title",
    understand: "remedies.c5Understand",
    consult: "remedies.c5Consult",
    remedy: "remedies.c5Remedy",
  },
];

export function RemediesPage() {
  const { t } = useI18n();

  return (
    <div className="container-page py-12">
      <header className="max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("remedies.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl leading-tight sm:text-5xl">
          {t("remedies.title")}
        </h1>
        <p className="mt-5 text-sm leading-relaxed text-brown/80">{t("remedies.intro")}</p>
      </header>

      <div className="mt-10 space-y-6">
        {CONCERNS.map((item) => (
          <article key={item.key} className="surface-card overflow-hidden">
            <div className="grid gap-0 md:grid-cols-4">
              <div className="bg-cream/70 p-6">
                <p className="text-xs uppercase tracking-[0.2em] text-gold">
                  {t("remedies.concern")}
                </p>
                <h2 className="mt-2 font-serif text-xl">{t(item.title)}</h2>
              </div>
              <div className="p-6">
                <p className="text-xs uppercase tracking-[0.2em] text-warm-grey">
                  {t("remedies.understand")}
                </p>
                <p className="mt-2 text-sm text-brown/80">{t(item.understand)}</p>
              </div>
              <div className="p-6 md:border-l md:border-soft-beige/70">
                <p className="text-xs uppercase tracking-[0.2em] text-warm-grey">
                  {t("remedies.consult")}
                </p>
                <p className="mt-2 text-sm text-brown/80">{t(item.consult)}</p>
              </div>
              <div className="bg-ivory p-6 md:border-l md:border-soft-beige/70">
                <p className="text-xs uppercase tracking-[0.2em] text-warm-grey">
                  {t("remedies.remedy")}
                </p>
                <p className="mt-2 text-sm text-brown/80">{t(item.remedy)}</p>
              </div>
            </div>
          </article>
        ))}
      </div>

      <div className="mt-10 flex flex-wrap items-center gap-4 rounded-lg border border-gold/40 bg-cream p-6">
        <p className="flex-1 text-sm text-brown/80">{t("remedies.ready")}</p>
        <ButtonLink to="/astrologers">{t("home.book")}</ButtonLink>
      </div>
    </div>
  );
}
