import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";

export interface BlogSummary {
  id: string;
  category: string;
  category_label: string;
  title: string;
  slug: string;
  excerpt: string;
  cover_image_url: string;
  author_name: string;
  published_at: string | null;
}

const CATEGORIES: { value: string; labelKey: TranslationKey }[] = [
  { value: "", labelKey: "blog.all" },
  { value: "ASTROLOGY", labelKey: "blog.astrology" },
  { value: "UJJAIN", labelKey: "blog.ujjain" },
  { value: "POOJA", labelKey: "blog.pooja" },
  { value: "PRODUCTS", labelKey: "blog.products" },
];

export function BlogPage() {
  const { t } = useI18n();
  const [category, setCategory] = useState("");

  const posts = useQuery({
    queryKey: ["blogs", category],
    queryFn: async () => {
      const response = await api.get<Envelope<BlogSummary[]>>("/blogs/", {
        params: { category: category || undefined, page_size: 30 },
      });
      return response.data.data;
    },
  });

  return (
    <div className="container-page py-12">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("blog.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("blog.title")}</h1>
        <p className="mt-2 max-w-2xl text-sm text-brown/80">{t("blog.intro")}</p>
      </header>

      <div className="mt-6 flex flex-wrap gap-2">
        {CATEGORIES.map((item) => (
          <button
            key={item.value || "all"}
            type="button"
            onClick={() => setCategory(item.value)}
            className={`rounded-full border px-3 py-1 text-sm ${
              category === item.value
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {t(item.labelKey)}
          </button>
        ))}
      </div>

      {posts.isPending ? <LoadingState label={t("blog.loading")} /> : null}
      {posts.isError ? (
        <ErrorState message={t("blog.error")} onRetry={() => posts.refetch()} />
      ) : null}
      {posts.data && posts.data.length === 0 ? (
        <div className="surface-card mt-6 p-6 text-sm text-warm-grey">
          {t("blog.empty")}
        </div>
      ) : null}

      <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {(posts.data ?? []).map((post) => (
          <article key={post.id} className="surface-card overflow-hidden">
            {post.cover_image_url ? (
              <img
                src={post.cover_image_url}
                alt=""
                className="h-44 w-full object-cover"
                loading="lazy"
              />
            ) : null}
            <div className="p-5">
              <p className="text-xs uppercase tracking-wide text-gold">{post.category_label}</p>
              <h2 className="mt-2 font-serif text-xl">
                <Link to={`/blogs/${post.slug}`} className="hover:text-burgundy">
                  {post.title}
                </Link>
              </h2>
              <p className="mt-2 text-sm text-brown/80">{post.excerpt}</p>
              <p className="mt-3 text-xs text-warm-grey">
                {post.author_name ? `${post.author_name} · ` : ""}
                {post.published_at
                  ? new Date(post.published_at).toLocaleDateString("en-IN", {
                      dateStyle: "medium",
                    })
                  : ""}
              </p>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
