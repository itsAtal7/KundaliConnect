import { ButtonLink } from "@/components/ui/Button";
import { useI18n, type TranslationKey } from "@/lib/i18n";

const VALUES: { title: TranslationKey; copy: TranslationKey }[] = [
  { title: "about.v1Title", copy: "about.v1Copy" },
  { title: "about.v2Title", copy: "about.v2Copy" },
  { title: "about.v3Title", copy: "about.v3Copy" },
  { title: "about.v4Title", copy: "about.v4Copy" },
  { title: "about.v5Title", copy: "about.v5Copy" },
];

const APPROACH: TranslationKey[] = [
  "about.approach1",
  "about.approach2",
  "about.approach3",
  "about.approach4",
];

export function AboutPage() {
  const { t } = useI18n();

  return (
    <div className="container-page py-12">
      <header className="max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("about.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl leading-tight sm:text-5xl">
          {t("about.title")}
        </h1>
        <p className="mt-5 text-base leading-relaxed text-brown/80">{t("about.intro")}</p>
      </header>

      <section className="mt-10 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="surface-card p-6 sm:p-8">
          <h2 className="font-serif text-2xl">{t("about.storyTitle")}</h2>
          <div className="mt-4 space-y-4 text-sm leading-relaxed text-brown/80">
            <p>{t("about.story1")}</p>
            <p>{t("about.story2")}</p>
            <p>{t("about.story3")}</p>
          </div>
        </div>

        <aside className="rounded-lg border border-gold/40 bg-cream p-6">
          <p className="font-serif text-xl text-maroon">{t("about.approachTitle")}</p>
          <ul className="mt-4 space-y-3 text-sm text-brown/80">
            {APPROACH.map((key) => (
              <li key={key}>{t(key)}</li>
            ))}
          </ul>
          <ButtonLink to="/astrologers" className="mt-6 w-full">
            {t("about.meet")}
          </ButtonLink>
        </aside>
      </section>

      <section className="mt-12">
        <h2 className="font-serif text-2xl">{t("about.valuesTitle")}</h2>
        <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {VALUES.map((value) => (
            <article key={value.title} className="surface-card p-6">
              <h3 className="font-serif text-xl">{t(value.title)}</h3>
              <p className="mt-2 text-sm text-brown/80">{t(value.copy)}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="mt-12 rounded-lg bg-burgundy px-6 py-10 text-ivory sm:px-10">
        <h2 className="font-serif text-3xl text-ivory">{t("about.whyTitle")}</h2>
        <p className="mt-4 max-w-3xl text-sm leading-relaxed text-soft-beige">
          {t("about.whyCopy")}
        </p>
      </section>
    </div>
  );
}
