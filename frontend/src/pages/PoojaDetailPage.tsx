import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { api, type Envelope, type PoojaServiceDetail } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function PoojaDetailPage() {
  const { t } = useI18n();
  const { slug = "" } = useParams();

  const service = useQuery({
    queryKey: ["pooja-service", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaServiceDetail>>(
        `/pooja-services/${slug}/`,
      );
      return response.data.data;
    },
    retry: false,
  });

  if (service.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label={t("poojadetail.loading")} />
      </div>
    );
  }

  if (service.isError || !service.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message={t("poojadetail.notFound")} />
      </div>
    );
  }

  const item = service.data;

  return (
    <div className="container-page py-12">
      <nav className="text-sm text-warm-grey">
        <Link to="/pooja" className="hover:text-burgundy">
          {t("nav.pooja")}
        </Link>
        <span aria-hidden> / </span>
        <span className="text-brown">{item.name}</span>
      </nav>

      <div className="mt-6 grid gap-8 lg:grid-cols-[1.6fr_1fr]">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-gold">
            {item.category.name}
          </p>
          <h1 className="mt-3 font-serif text-4xl">{item.name}</h1>
          {item.what_it_is ? (
            <p className="mt-4 text-base leading-relaxed text-brown/80">{item.what_it_is}</p>
          ) : null}

          <div className="mt-8 space-y-6 text-sm leading-relaxed text-brown/80">
            {item.traditional_significance ? (
              <section>
                <h2 className="font-serif text-xl text-maroon">{t("poojadetail.significance")}</h2>
                <p className="mt-2">{item.traditional_significance}</p>
              </section>
            ) : null}

            {item.suitable_for ? (
              <section>
                <h2 className="font-serif text-xl text-maroon">{t("poojadetail.suitable")}</h2>
                <p className="mt-2">{item.suitable_for}</p>
              </section>
            ) : null}

            {item.inclusions.length > 0 ? (
              <section>
                <h2 className="font-serif text-xl text-maroon">{t("poojadetail.included")}</h2>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {item.inclusions.map((entry) => (
                    <li key={entry}>{entry}</li>
                  ))}
                </ul>
              </section>
            ) : null}

            {item.what_customer_receives ? (
              <section>
                <h2 className="font-serif text-xl text-maroon">{t("poojadetail.receive")}</h2>
                <p className="mt-2">{item.what_customer_receives}</p>
              </section>
            ) : null}

            {item.proof_policy ? (
              <section>
                <h2 className="font-serif text-xl text-maroon">{t("poojadetail.proof")}</h2>
                <p className="mt-2">{item.proof_policy}</p>
              </section>
            ) : null}
          </div>
        </div>

        <aside className="space-y-4">
          <div className="surface-card p-6">
            <p className="text-2xl font-medium text-maroon">
              {formatINR(item.effective_price)}
            </p>
            {item.discount_price ? (
              <p className="text-sm text-warm-grey line-through">
                {formatINR(item.price)}
              </p>
            ) : null}
            <p className="mt-1 text-xs text-warm-grey">{t("poojadetail.platformFee")}</p>

            <dl className="mt-5 space-y-3 text-sm text-brown/80">
              {item.astrologer ? (
                <div>
                  <dt className="text-warm-grey">{t("poojadetail.astrologer")}</dt>
                  <dd>
                    <Link
                      to={`/astrologers/${item.astrologer.slug}`}
                      className="text-burgundy underline"
                    >
                      {item.astrologer.display_name}
                    </Link>
                  </dd>
                </div>
              ) : null}
              <div>
                <dt className="text-warm-grey">{t("poojadetail.where")}</dt>
                <dd>{item.performed_at || t("poojadetail.whereDefault")}</dd>
              </div>
              <div>
                <dt className="text-warm-grey">{t("poojadetail.duration")}</dt>
                <dd>{item.duration_text || t("poojadetail.durationDefault")}</dd>
              </div>
              <div>
                <dt className="text-warm-grey">{t("poojadetail.date")}</dt>
                <dd>{t("poojadetail.dateCopy")}</dd>
              </div>
            </dl>

            <ButtonLink to={`/pooja/${item.slug}/book`} className="mt-5 w-full">
              {t("poojadetail.book")}
            </ButtonLink>
          </div>

          <div className="rounded-lg border border-gold/40 bg-cream p-5 text-sm text-brown/80">
            <p className="font-serif text-lg text-maroon">{t("poojadetail.note")}</p>
            <p className="mt-2">{item.disclaimer}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
