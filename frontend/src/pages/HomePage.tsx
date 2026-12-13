import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { ProductCard } from "@/components/ProductCard";
import { ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  type ConsultationCategory,
  type Envelope,
  type ProductSummary,
  type PublicSettings,
} from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";

interface Testimonial {
  id: string;
  name: string;
  location: string;
  quote: string;
  rating: number | null;
}

const HOW_IT_WORKS: { title: TranslationKey; copy: TranslationKey }[] = [
  { title: "home.how1Title", copy: "home.how1Copy" },
  { title: "home.how2Title", copy: "home.how2Copy" },
  { title: "home.how3Title", copy: "home.how3Copy" },
  { title: "home.how4Title", copy: "home.how4Copy" },
];

const OFFERS: {
  title: TranslationKey;
  copy: TranslationKey;
  cta: TranslationKey;
  to: string;
}[] = [
  { title: "home.offer1Title", copy: "home.offer1Copy", cta: "home.offer1Cta", to: "/astrologers" },
  { title: "home.offer2Title", copy: "home.offer2Copy", cta: "home.offer2Cta", to: "/pooja" },
  { title: "home.offer3Title", copy: "home.offer3Copy", cta: "home.offer3Cta", to: "/shop" },
];

export function HomePage() {
  const { t } = useI18n();
  const settings = useQuery({
    queryKey: ["public-settings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PublicSettings>>("/settings/public/");
      return response.data.data;
    },
  });

  const testimonials = useQuery({
    queryKey: ["testimonials"],
    queryFn: async () => {
      const response = await api.get<Envelope<Testimonial[]>>("/testimonials/");
      return response.data.data;
    },
  });

  const featured = useQuery({
    queryKey: ["products", "featured"],
    queryFn: async () => {
      const response = await api.get<Envelope<ProductSummary[]>>("/products/", {
        params: { is_featured: "true", page_size: 4 },
      });
      return response.data.data;
    },
  });

  const categories = useQuery({
    queryKey: ["consultation-categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConsultationCategory[]>>(
        "/consultation-categories/",
      );
      return response.data.data;
    },
  });

  return (
    <div>
      <section className="bg-ivory">
        <div className="container-page grid gap-10 py-16 md:grid-cols-[1.2fr_1fr] md:items-center">
          <div>
            <p className="text-xs uppercase tracking-[0.25em] text-gold">
              {t("home.badge")}
            </p>
            <h1 className="mt-4 font-serif text-4xl leading-tight sm:text-5xl">
              {settings.data?.hero_title || t("home.heroTitle")}
            </h1>
            <p className="mt-4 max-w-xl text-base text-brown/80">
              {settings.data?.hero_subtitle || t("home.heroSubtitle")}
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <ButtonLink to="/astrologers">{t("home.book")}</ButtonLink>
              <ButtonLink to="/shop" variant="ghost">
                {t("home.shop")}
              </ButtonLink>
            </div>
            <p className="mt-5 text-xs text-warm-grey">{t("home.trust")}</p>
          </div>
          <div className="relative overflow-hidden rounded-lg border border-gold/50 bg-cream p-8">
            <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-transparent via-gold to-transparent" />
            <p className="font-serif text-2xl text-maroon">तत्त्वमसि</p>
            <p className="mt-4 text-sm text-brown/80">{t("home.cardCopy")}</p>
          </div>
        </div>
      </section>

      <div className="filigree-divider" />

      <section className="container-page py-14">
        <h2 className="font-serif text-2xl">{t("home.offerTitle")}</h2>
        <div className="mt-6 grid gap-5 md:grid-cols-3">
          {OFFERS.map((card) => (
            <article key={card.title} className="surface-card flex flex-col p-6">
              <h3 className="font-serif text-xl">{t(card.title)}</h3>
              <p className="mt-2 flex-1 text-sm text-brown/80">{t(card.copy)}</p>
              <Link
                to={card.to}
                className="mt-4 text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
              >
                {t(card.cta)}
              </Link>
            </article>
          ))}
        </div>
      </section>

      <section className="bg-cream/60 py-14">
        <div className="container-page">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-serif text-2xl">{t("home.categories")}</h2>
              <p className="mt-1 text-sm text-brown/80">{t("home.categoriesCopy")}</p>
            </div>
            <ButtonLink to="/astrologers" variant="ghost">
              {t("home.allAstrologers")}
            </ButtonLink>
          </div>

          {categories.isPending ? <LoadingState label={t("home.loadingCategories")} /> : null}
          {categories.isError ? (
            <ErrorState
              message={t("home.categoriesError")}
              onRetry={() => categories.refetch()}
            />
          ) : null}

          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {(categories.data ?? []).map((category) => (
              <Link
                key={category.id}
                to={`/astrologers?category=${category.slug}`}
                className="surface-card group p-5 transition-colors hover:border-gold"
              >
                <h3 className="font-serif text-lg group-hover:text-burgundy">{category.name}</h3>
                <p className="mt-1 text-sm text-brown/80">{category.short_description}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="container-page py-14">
        <h2 className="font-serif text-2xl">{t("home.how")}</h2>
        <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {HOW_IT_WORKS.map((item, index) => (
            <article key={item.title} className="border-t border-gold/50 pt-4">
              <p className="text-xs uppercase tracking-[0.2em] text-gold">0{index + 1}</p>
              <h3 className="mt-2 font-serif text-lg">{t(item.title)}</h3>
              <p className="mt-1 text-sm text-brown/80">{t(item.copy)}</p>
            </article>
          ))}
        </div>
      </section>

      {testimonials.data && testimonials.data.length > 0 ? (
        <section className="container-page py-14">
          <h2 className="font-serif text-2xl">{t("home.testimonials")}</h2>
          <p className="mt-1 text-sm text-brown/80">{t("home.testimonialsCopy")}</p>
          <div className="mt-6 grid gap-5 md:grid-cols-3">
            {testimonials.data.map((item) => (
              <blockquote key={item.id} className="surface-card p-5">
                <p className="text-sm text-brown/90">“{item.quote}”</p>
                <footer className="mt-3 text-xs text-warm-grey">
                  {item.name}
                  {item.location ? ` · ${item.location}` : ""}
                  {item.rating ? ` · ${"★".repeat(item.rating)}` : ""}
                </footer>
              </blockquote>
            ))}
          </div>
        </section>
      ) : null}

      <section className="bg-cream/60 py-14">
        <div className="container-page">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 className="font-serif text-2xl">{t("home.featured")}</h2>
            <ButtonLink to="/shop" variant="ghost">
              {t("home.fullShop")}
            </ButtonLink>
          </div>

          {featured.isPending ? <LoadingState /> : null}
          {featured.isError ? (
            <ErrorState
              message={t("home.catalogueError")}
              onRetry={() => featured.refetch()}
            />
          ) : null}
          {featured.data && featured.data.length > 0 ? (
            <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {featured.data.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>
          ) : null}
        </div>
      </section>

      <section className="container-page py-14">
        <div className="rounded-lg bg-burgundy px-6 py-10 text-ivory sm:px-10">
          <h2 className="font-serif text-3xl text-ivory">{t("home.question")}</h2>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-soft-beige">
            {t("home.questionCopy")}
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <ButtonLink to="/astrologers" variant="gold">
              {t("home.findAstrologer")}
            </ButtonLink>
            <ButtonLink
              to="/remedies"
              variant="ghost"
              className="border-ivory/40 text-soft-beige hover:bg-maroon"
            >
              {t("home.exploreRemedies")}
            </ButtonLink>
          </div>
        </div>
      </section>
    </div>
  );
}
