import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

type FieldType = "text" | "textarea" | "number" | "checkbox" | "select" | "date";

interface Field {
  key: string;
  label: string;
  type?: FieldType;
  options?: { value: string; label: string }[];
  required?: boolean;
  full?: boolean;
}

interface SectionConfig {
  key: string;
  title: string;
  hint: string;
  endpoint: string;
  idKey: string;
  fields: Field[];
  columns: { key: string; label: string }[];
  defaults: Record<string, unknown>;
}

const SECTIONS: SectionConfig[] = [
  {
    key: "blogs",
    title: "Blog posts",
    hint: "Knowledge Centre posts. Drafts are hidden from the public site.",
    endpoint: "/admin/blogs/",
    idKey: "id",
    fields: [
      {
        key: "category",
        label: "Category",
        type: "select",
        required: true,
        options: [
          { value: "ASTROLOGY", label: "Astrology" },
          { value: "UJJAIN", label: "Ujjain & spirituality" },
          { value: "POOJA", label: "Pooja & remedies" },
          { value: "PRODUCTS", label: "Spiritual products" },
        ],
      },
      { key: "title", label: "Title", required: true },
      { key: "slug", label: "Slug (blank = from title)" },
      { key: "excerpt", label: "Short summary", full: true },
      { key: "content", label: "Content", type: "textarea", required: true, full: true },
      { key: "cover_image_url", label: "Cover image URL", full: true },
      { key: "author_name", label: "Author name" },
      { key: "is_published", label: "Published", type: "checkbox" },
    ],
    columns: [
      { key: "title", label: "Title" },
      { key: "category", label: "Category" },
      { key: "is_published", label: "Published" },
    ],
    defaults: {
      category: "ASTROLOGY",
      title: "",
      slug: "",
      excerpt: "",
      content: "",
      cover_image_url: "",
      author_name: "",
      is_published: false,
    },
  },
  {
    key: "faqs",
    title: "FAQs",
    hint: "Questions shown on the FAQ page, grouped by topic.",
    endpoint: "/admin/faqs/",
    idKey: "id",
    fields: [
      {
        key: "group",
        label: "Group",
        type: "select",
        required: true,
        options: [
          { value: "CONSULTATION", label: "Consultation" },
          { value: "POOJA", label: "Pooja & Anushthan" },
          { value: "PRODUCTS", label: "Products" },
          { value: "GENERAL", label: "General" },
        ],
      },
      { key: "question", label: "Question", required: true, full: true },
      { key: "answer", label: "Answer", type: "textarea", required: true, full: true },
      { key: "sort_order", label: "Sort order", type: "number" },
      { key: "is_published", label: "Published", type: "checkbox" },
    ],
    columns: [
      { key: "question", label: "Question" },
      { key: "group", label: "Group" },
      { key: "is_published", label: "Published" },
    ],
    defaults: { group: "GENERAL", question: "", answer: "", sort_order: 0, is_published: true },
  },
  {
    key: "policies",
    title: "Policy pages",
    hint: "Legal and policy text. Keep the version and legal review flag current.",
    endpoint: "/admin/legal-pages/",
    idKey: "slug",
    fields: [
      { key: "slug", label: "Slug", required: true },
      { key: "title", label: "Title", required: true },
      { key: "version", label: "Version" },
      { key: "effective_date", label: "Effective date", type: "date" },
      { key: "content", label: "Content", type: "textarea", required: true, full: true },
      { key: "sort_order", label: "Sort order", type: "number" },
      { key: "reviewed_by_legal", label: "Reviewed by legal", type: "checkbox" },
      { key: "is_published", label: "Published", type: "checkbox" },
    ],
    columns: [
      { key: "title", label: "Title" },
      { key: "slug", label: "Slug" },
      { key: "version", label: "Version" },
      { key: "is_published", label: "Published" },
    ],
    defaults: {
      slug: "",
      title: "",
      version: "1.0",
      effective_date: "",
      content: "",
      sort_order: 0,
      reviewed_by_legal: false,
      is_published: true,
    },
  },
  {
    key: "testimonials",
    title: "Testimonials",
    hint: "Real customer quotes only. Publish only with the customer's consent.",
    endpoint: "/admin/testimonials/",
    idKey: "id",
    fields: [
      { key: "name", label: "Customer name", required: true },
      { key: "location", label: "Location" },
      { key: "quote", label: "Quote", type: "textarea", required: true, full: true },
      { key: "rating", label: "Rating (1-5, optional)", type: "number" },
      { key: "sort_order", label: "Sort order", type: "number" },
      { key: "is_published", label: "Published", type: "checkbox" },
    ],
    columns: [
      { key: "name", label: "Name" },
      { key: "quote", label: "Quote" },
      { key: "is_published", label: "Published" },
    ],
    defaults: {
      name: "",
      location: "",
      quote: "",
      rating: null,
      sort_order: 0,
      is_published: false,
    },
  },
];

export function AdminContentPage() {
  const [active, setActive] = useState(SECTIONS[0].key);
  const section = SECTIONS.find((item) => item.key === active) ?? SECTIONS[0];

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Content</p>
        <h1 className="mt-2 font-serif text-3xl">Content</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Edit the blog, FAQs, policy pages and customer testimonials.
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        {SECTIONS.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setActive(item.key)}
            className={`rounded-full border px-3 py-1 text-sm ${
              active === item.key
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {item.title}
          </button>
        ))}
      </div>

      <ContentSection key={section.key} config={section} />
    </div>
  );
}

function ContentSection({ config }: { config: SectionConfig }) {
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null);
  const [creating, setCreating] = useState(false);
  const [draft, setDraft] = useState<Record<string, unknown>>(config.defaults);
  const [error, setError] = useState<string | null>(null);

  const list = useQuery({
    queryKey: ["admin-content", config.key],
    queryFn: async () => {
      const response = await api.get<Envelope<Record<string, unknown>[]>>(config.endpoint, {
        params: { page_size: 100 },
      });
      return response.data.data;
    },
  });

  function startCreate() {
    setCreating(true);
    setEditing(null);
    setDraft({ ...config.defaults });
    setError(null);
  }

  function startEdit(item: Record<string, unknown>) {
    setCreating(false);
    setEditing(item);
    const next: Record<string, unknown> = {};
    for (const field of config.fields) {
      const value = item[field.key];
      next[field.key] =
        field.type === "date" && value ? String(value).slice(0, 10) : (value ?? "");
    }
    setDraft(next);
    setError(null);
  }

  function close() {
    setEditing(null);
    setCreating(false);
    setError(null);
  }

  const save = useMutation({
    mutationFn: async () => {
      const payload: Record<string, unknown> = {};
      for (const field of config.fields) {
        let value = draft[field.key];
        if (field.type === "number") {
          value = value === "" || value === null ? null : Number(value);
        }
        if (field.type === "date" && value === "") value = null;
        payload[field.key] = value;
      }
      if (creating) {
        await api.post(config.endpoint, payload);
      } else if (editing) {
        const id = editing[config.idKey];
        await api.patch(`${config.endpoint}${id}/`, payload);
      }
    },
    onSuccess: async () => {
      setError(null);
      close();
      await queryClient.invalidateQueries({ queryKey: ["admin-content", config.key] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: async (item: Record<string, unknown>) => {
      await api.delete(`${config.endpoint}${item[config.idKey]}/`);
    },
    onSuccess: async () => {
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-content", config.key] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <section className="surface-card space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-serif text-xl">{config.title}</h2>
          <p className="mt-1 text-sm text-warm-grey">{config.hint}</p>
        </div>
        <Button onClick={startCreate}>Add new</Button>
      </div>

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}

      {creating || editing ? (
        <form
          className="grid gap-3 rounded-md border border-soft-beige bg-cream/40 p-4 md:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          {config.fields.map((field) => {
            const value = draft[field.key];
            const className =
              "mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2 text-sm";
            return (
              <label
                key={field.key}
                className={`text-sm ${field.full ? "md:col-span-2" : ""} ${
                  field.type === "checkbox" ? "flex items-center gap-2 pt-5" : ""
                }`}
              >
                {field.type === "checkbox" ? (
                  <>
                    <input
                      type="checkbox"
                      checked={Boolean(value)}
                      onChange={(event) =>
                        setDraft((current) => ({
                          ...current,
                          [field.key]: event.target.checked,
                        }))
                      }
                      className="h-4 w-4 accent-burgundy"
                    />
                    {field.label}
                  </>
                ) : (
                  <>
                    <span className="block text-warm-grey">{field.label}</span>
                    {field.type === "textarea" ? (
                      <textarea
                        rows={6}
                        required={field.required}
                        value={String(value ?? "")}
                        onChange={(event) =>
                          setDraft((current) => ({
                            ...current,
                            [field.key]: event.target.value,
                          }))
                        }
                        className={className}
                      />
                    ) : field.type === "select" ? (
                      <select
                        required={field.required}
                        value={String(value ?? "")}
                        onChange={(event) =>
                          setDraft((current) => ({
                            ...current,
                            [field.key]: event.target.value,
                          }))
                        }
                        className={className}
                      >
                        {(field.options ?? []).map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={field.type ?? "text"}
                        required={field.required}
                        value={String(value ?? "")}
                        onChange={(event) =>
                          setDraft((current) => ({
                            ...current,
                            [field.key]: event.target.value,
                          }))
                        }
                        className={className}
                      />
                    )}
                  </>
                )}
              </label>
            );
          })}
          <div className="flex gap-3 md:col-span-2">
            <Button type="submit" disabled={save.isPending}>
              {creating ? "Create" : "Save"}
            </Button>
            <Button type="button" variant="ghost" onClick={close}>
              Cancel
            </Button>
          </div>
        </form>
      ) : null}

      {list.isPending ? <LoadingState label="Loading…" /> : null}
      {list.isError ? (
        <ErrorState message="Content could not be loaded." onRetry={() => list.refetch()} />
      ) : null}
      {list.data && list.data.length === 0 ? (
        <EmptyState title="Nothing yet" hint="Use Add new to create the first entry." />
      ) : null}

      {list.data && list.data.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                {config.columns.map((column) => (
                  <th key={column.key} className="px-3 py-2">
                    {column.label}
                  </th>
                ))}
                <th className="px-3 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {list.data.map((item) => (
                <tr key={String(item[config.idKey])}>
                  {config.columns.map((column) => (
                    <td key={column.key} className="max-w-[320px] truncate px-3 py-2">
                      {typeof item[column.key] === "boolean"
                        ? item[column.key]
                          ? "Yes"
                          : "No"
                        : String(item[column.key] ?? "")}
                    </td>
                  ))}
                  <td className="px-3 py-2 text-right">
                    <span className="flex justify-end gap-3">
                      <button
                        type="button"
                        onClick={() => startEdit(item)}
                        className="text-xs text-burgundy underline"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          const ok = await confirm({
                            title: "Delete this entry?",
                            message: "This entry will be removed from the public site.",
                            confirmLabel: "Delete",
                            tone: "danger",
                          });
                          if (ok) remove.mutate(item);
                        }}
                        className="text-xs text-red-700 underline"
                      >
                        Delete
                      </button>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
