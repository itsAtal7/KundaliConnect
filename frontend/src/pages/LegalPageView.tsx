import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope, type LegalPagePageData } from "@/lib/api";

function renderContent(content: string) {
  return content
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, index) => {
      if (line.startsWith("## ")) {
        return (
          <h2 key={index} className="mt-8 font-serif text-2xl">
            {line.slice(3)}
          </h2>
        );
      }
      if (line.startsWith("# ")) {
        return (
          <h1 key={index} className="font-serif text-3xl">
            {line.slice(2)}
          </h1>
        );
      }
      return (
        <p key={index} className="mt-3 text-sm leading-relaxed text-brown/80">
          {line}
        </p>
      );
    });
}

export function LegalPageView() {
  const { slug = "" } = useParams();

  const page = useQuery({
    queryKey: ["legal-page", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<LegalPagePageData>>(
        `/legal-pages/${slug}/`,
      );
      return response.data.data;
    },
    retry: false,
  });

  if (page.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading policy…" />
      </div>
    );
  }

  if (page.isError || !page.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message="This policy page could not be found." />
        <div className="mt-6 text-center">
          <Link to="/" className="text-sm text-burgundy underline">
            Return home
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container-page py-12">
      <header className="max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Policies</p>
        <h1 className="mt-3 font-serif text-4xl">{page.data.title}</h1>
        <p className="mt-3 text-sm text-warm-grey">
          Version {page.data.version}
          {page.data.effective_date ? ` · Effective ${page.data.effective_date}` : null}
        </p>
        {page.data.legal_review_pending ? (
          <p className="mt-4 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
            This policy text is published as a draft. Legal review is still pending before
            launch, so please treat it as provisional.
          </p>
        ) : null}
      </header>

      <article className="mt-8 max-w-3xl border-t border-soft-beige/70 pt-6">
        {renderContent(page.data.content)}
      </article>

      <p className="mt-10 text-sm text-warm-grey">
        See the full{" "}
        <Link to="/legal/disclaimer" className="text-burgundy underline">
          disclaimer
        </Link>{" "}
        or{" "}
        <Link to="/contact" className="text-burgundy underline">
          contact us
        </Link>{" "}
        with questions.
      </p>
    </div>
  );
}
