import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface BlogDetail {
  id: string;
  category_label: string;
  title: string;
  slug: string;
  excerpt: string;
  content: string;
  cover_image_url: string;
  author_name: string;
  published_at: string | null;
  meta_title: string;
  meta_description: string;
  related: {
    id: string;
    title: string;
    slug: string;
    excerpt: string;
  }[];
}

export function BlogPostPage() {
  const { t } = useI18n();
  const { slug = "" } = useParams();

  const post = useQuery({
    queryKey: ["blog", slug],
    enabled: Boolean(slug),
    queryFn: async () => {
      const response = await api.get<Envelope<BlogDetail>>(`/blogs/${slug}/`);
      return response.data.data;
    },
  });

  useEffect(() => {
    if (!post.data) return;
    document.title = post.data.meta_title || post.data.title;
    const meta = document.querySelector('meta[name="description"]');
    if (meta && post.data.meta_description) {
      meta.setAttribute("content", post.data.meta_description);
    }
  }, [post.data]);

  if (post.isPending) {
    return (
      <div className="container-page py-12">
        <LoadingState label={t("blogpost.loading")} />
      </div>
    );
  }

  if (post.isError || !post.data) {
    return (
      <div className="container-page py-12">
        <ErrorState message={t("blogpost.notFound")} />
        <p className="mt-4 text-center">
          <Link to="/blogs" className="text-sm text-burgundy underline">
            {t("blogpost.back")}
          </Link>
        </p>
      </div>
    );
  }

  const item = post.data;
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: item.title,
    description: item.meta_description || item.excerpt,
    datePublished: item.published_at,
    author: { "@type": "Person", name: item.author_name || "Ujjain" },
    image: item.cover_image_url || undefined,
  };

  return (
    <div className="container-page py-12">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <nav className="text-sm text-warm-grey">
        <Link to="/blogs" className="hover:text-burgundy">
          {t("blog.badge")}
        </Link>
        <span className="mx-2">/</span>
        <span className="text-brown">{item.category_label}</span>
      </nav>

      <article className="mx-auto mt-6 max-w-3xl">
        <h1 className="font-serif text-4xl leading-tight">{item.title}</h1>
        <p className="mt-3 text-sm text-warm-grey">
          {item.author_name ? `${item.author_name} · ` : ""}
          {item.published_at
            ? new Date(item.published_at).toLocaleDateString("en-IN", {
                dateStyle: "long",
              })
            : ""}
        </p>
        {item.cover_image_url ? (
          <img
            src={item.cover_image_url}
            alt=""
            className="mt-6 w-full rounded-lg border border-soft-beige object-cover"
          />
        ) : null}
        <div className="prose prose-stone mt-6 max-w-none whitespace-pre-line text-brown/90">
          {item.content}
        </div>
      </article>

      {item.related.length > 0 ? (
        <section className="mx-auto mt-12 max-w-3xl">
          <h2 className="font-serif text-2xl">{t("blogpost.more")}</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {item.related.map((related) => (
              <Link
                key={related.id}
                to={`/blogs/${related.slug}`}
                className="surface-card p-4 hover:border-gold"
              >
                <p className="font-serif text-lg">{related.title}</p>
                <p className="mt-1 text-sm text-brown/80">{related.excerpt}</p>
              </Link>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
