import { useEffect } from "react";

function setMeta(name: string, content: string) {
  let tag = document.querySelector(`meta[name="${name}"]`);
  if (!tag) {
    tag = document.createElement("meta");
    tag.setAttribute("name", name);
    document.head.appendChild(tag);
  }
  tag.setAttribute("content", content);
}

function setCanonical(href: string) {
  let tag = document.querySelector('link[rel="canonical"]') as HTMLLinkElement | null;
  if (!tag) {
    tag = document.createElement("link");
    tag.setAttribute("rel", "canonical");
    document.head.appendChild(tag);
  }
  tag.setAttribute("href", href);
}

interface SeoOptions {
  title: string;
  description: string;
  path: string;
  breadcrumbs?: { name: string; path: string }[];
  jsonLd?: Record<string, unknown>;
}

/** Set the page title, meta description, canonical URL and optional JSON-LD. */
export function useSeo({ title, description, path, breadcrumbs, jsonLd }: SeoOptions) {
  useEffect(() => {
    document.title = title;
    setMeta("description", description);
    const base = window.location.origin;
    setCanonical(`${base}${path}`);

    let script: HTMLScriptElement | null = null;
    const graph: Record<string, unknown>[] = [];
    if (jsonLd) graph.push(jsonLd);
    if (breadcrumbs && breadcrumbs.length > 0) {
      graph.push({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        itemListElement: breadcrumbs.map((crumb, index) => ({
          "@type": "ListItem",
          position: index + 1,
          name: crumb.name,
          item: `${base}${crumb.path}`,
        })),
      });
    }
    if (graph.length > 0) {
      script = document.createElement("script");
      script.type = "application/ld+json";
      script.text = JSON.stringify(graph.length === 1 ? graph[0] : graph);
      document.head.appendChild(script);
    }
    return () => {
      if (script) script.remove();
    };
  }, [title, description, path, breadcrumbs, jsonLd]);
}
