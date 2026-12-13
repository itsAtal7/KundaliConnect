import { useQuery } from "@tanstack/react-query";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope, type FaqGroup } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function FaqPage() {
  const { t } = useI18n();
  const faqs = useQuery({
    queryKey: ["faqs"],
    queryFn: async () => {
      const response = await api.get<Envelope<FaqGroup[]>>("/faqs/");
      return response.data.data;
    },
  });

  return (
    <div className="container-page py-12">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("faq.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("faq.title")}</h1>
        <p className="mt-3 text-sm text-brown/80">{t("faq.intro")}</p>
      </header>

      {faqs.isPending ? <LoadingState label={t("faq.loading")} /> : null}
      {faqs.isError ? (
        <ErrorState message={t("faq.error")} onRetry={() => faqs.refetch()} />
      ) : null}

      <div className="mt-8 space-y-10">
        {(faqs.data ?? []).map((group) => (
          <section key={group.group}>
            <h2 className="font-serif text-2xl">{group.label}</h2>
            <div className="mt-4 divide-y divide-soft-beige/70 border-y border-soft-beige/70">
              {group.items.map((item) => (
                <details key={item.id} className="group py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-sm font-medium text-maroon">
                    {item.question}
                    <span aria-hidden className="text-gold transition-transform group-open:rotate-45">
                      +
                    </span>
                  </summary>
                  <p className="mt-3 max-w-3xl text-sm leading-relaxed text-brown/80">
                    {item.answer}
                  </p>
                </details>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
