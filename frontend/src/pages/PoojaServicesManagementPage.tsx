import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import {
  api,
  apiErrorMessage,
  type Envelope,
  type PoojaCategory,
  type PoojaServiceDetail,
} from "@/lib/api";
import { formatINR } from "@/lib/format";

interface PoojaDraft {
  category: string;
  name: string;
  what_it_is: string;
  traditional_significance: string;
  suitable_for: string;
  inclusions: string;
  performed_at: string;
  duration_text: string;
  price: string;
  discount_price: string;
  what_customer_receives: string;
  proof_policy: string;
  image_url: string;
  gallery: string;
  is_active: boolean;
  is_ujjain_special: boolean;
  sort_order: string;
  disclaimer: string;
}

const EMPTY_DRAFT: PoojaDraft = {
  category: "",
  name: "",
  what_it_is: "",
  traditional_significance: "",
  suitable_for: "",
  inclusions: "",
  performed_at: "",
  duration_text: "",
  price: "",
  discount_price: "",
  what_customer_receives: "",
  proof_policy: "",
  image_url: "",
  gallery: "",
  is_active: true,
  is_ujjain_special: false,
  sort_order: "0",
  disclaimer: "",
};

function splitList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function toDraft(service: PoojaServiceDetail): PoojaDraft {
  return {
    category: service.category.id,
    name: service.name,
    what_it_is: service.what_it_is,
    traditional_significance: service.traditional_significance,
    suitable_for: service.suitable_for,
    inclusions: service.inclusions.join(", "),
    performed_at: service.performed_at,
    duration_text: service.duration_text,
    price: service.price,
    discount_price: service.discount_price ?? "",
    what_customer_receives: service.what_customer_receives,
    proof_policy: service.proof_policy,
    image_url: service.image_url,
    gallery: service.gallery.join(", "),
    is_active: service.is_active,
    is_ujjain_special: service.is_ujjain_special,
    sort_order: String(service.sort_order),
    disclaimer: service.disclaimer,
  };
}

export function PoojaServicesManagementPage() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editingSlug, setEditingSlug] = useState<string | null>(null);
  const [draft, setDraft] = useState<PoojaDraft>(EMPTY_DRAFT);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const categories = useQuery({
    queryKey: ["pooja-categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaCategory[]>>("/pooja-categories/");
      return response.data.data;
    },
  });

  const services = useQuery({
    queryKey: ["admin-pooja-services"],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaServiceDetail[]>>("/pooja-services/", {
        params: { manage: 1, page_size: 100 },
      });
      return response.data.data;
    },
  });

  const visibleServices = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return services.data ?? [];
    return (services.data ?? []).filter((service) =>
      `${service.name} ${service.category.name}`.toLocaleLowerCase().includes(query),
    );
  }, [search, services.data]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    const payload = {
      category: draft.category,
      name: draft.name.trim(),
      what_it_is: draft.what_it_is,
      traditional_significance: draft.traditional_significance,
      suitable_for: draft.suitable_for,
      inclusions: splitList(draft.inclusions),
      performed_at: draft.performed_at,
      duration_text: draft.duration_text,
      price: draft.price,
      discount_price: draft.discount_price.trim() || null,
      what_customer_receives: draft.what_customer_receives,
      proof_policy: draft.proof_policy,
      image_url: draft.image_url,
      gallery: splitList(draft.gallery),
      is_active: draft.is_active,
      is_ujjain_special: draft.is_ujjain_special,
      sort_order: Number(draft.sort_order || 0),
      disclaimer: draft.disclaimer,
    };

    try {
      if (editingSlug) {
        await api.patch(`/pooja-services/${editingSlug}/`, payload);
        toast.success("Pooja service updated.");
      } else {
        await api.post("/pooja-services/", payload);
        toast.success("Pooja service created.");
      }
      setFormOpen(false);
      setEditingSlug(null);
      setDraft(EMPTY_DRAFT);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["admin-pooja-services"] }),
        queryClient.invalidateQueries({ queryKey: ["pooja-services"] }),
      ]);
    } catch (error) {
      setFormError(apiErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  function startCreate() {
    setEditingSlug(null);
    setDraft({ ...EMPTY_DRAFT, category: categories.data?.[0]?.id ?? "" });
    setFormError(null);
    setFormOpen(true);
  }

  async function startEdit(slug: string) {
    setFormError(null);
    try {
      const response = await api.get<Envelope<PoojaServiceDetail>>(
        `/pooja-services/${slug}/`,
        { params: { manage: 1 } },
      );
      setDraft(toDraft(response.data.data));
      setEditingSlug(slug);
      setFormOpen(true);
    } catch (error) {
      setFormError(apiErrorMessage(error));
    }
  }

  function update<K extends keyof PoojaDraft>(key: K, value: PoojaDraft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  async function remove(service: PoojaServiceDetail) {
    const answer = await confirm({
      title: "Remove this pooja service?",
      message: `${service.name} will be removed from the public list. Existing bookings will not be changed.`,
      confirmLabel: "Remove service",
      tone: "danger",
    });
    if (!answer) return;

    try {
      await api.delete(`/pooja-services/${service.slug}/`);
      toast.success("Pooja service removed.");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["admin-pooja-services"] }),
        queryClient.invalidateQueries({ queryKey: ["pooja-services"] }),
      ]);
    } catch (error) {
      toast.error(apiErrorMessage(error));
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Shared catalogue</p>
          <h1 className="mt-2 font-serif text-3xl">Pooja services</h1>
          <p className="mt-1 text-sm text-warm-grey">
            Manage the offerings shown on the public Pooja page.
          </p>
        </div>
        <Button type="button" onClick={startCreate} disabled={!categories.data?.length}>
          Add pooja service
        </Button>
      </header>

      {categories.isError ? (
        <ErrorState
          message="Pooja categories could not be loaded."
          onRetry={() => categories.refetch()}
        />
      ) : null}
      {categories.data?.length === 0 ? (
        <p role="alert" className="text-sm text-burgundy">
          No active Pooja categories are available. Add or activate a category before creating
          a service.
        </p>
      ) : null}

      {formOpen ? (
        <section className="surface-card p-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="font-serif text-xl">
                {editingSlug ? "Edit pooja service" : "Add pooja service"}
              </h2>
              <p className="mt-1 text-sm text-warm-grey">
                Changes here update the customer-facing Pooja catalogue.
              </p>
            </div>
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setFormOpen(false);
                setFormError(null);
              }}
            >
              Close
            </Button>
          </div>

          {formError ? (
            <p role="alert" className="mt-4 text-sm text-burgundy">
              {formError}
            </p>
          ) : null}

          <form onSubmit={save} className="mt-5 grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Name</span>
              <input
                required
                value={draft.name}
                onChange={(event) => update("name", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Category</span>
              <select
                required
                value={draft.category}
                onChange={(event) => update("category", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              >
                <option value="">Choose a category</option>
                {(categories.data ?? []).map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Price (INR)</span>
              <input
                required
                type="number"
                min="0.01"
                step="0.01"
                value={draft.price}
                onChange={(event) => update("price", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Discounted price (optional)</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={draft.discount_price}
                onChange={(event) => update("discount_price", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Duration</span>
              <input
                value={draft.duration_text}
                onChange={(event) => update("duration_text", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Performed at</span>
              <input
                value={draft.performed_at}
                onChange={(event) => update("performed_at", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">What it is</span>
              <textarea
                rows={2}
                value={draft.what_it_is}
                onChange={(event) => update("what_it_is", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Traditional significance</span>
              <textarea
                rows={2}
                value={draft.traditional_significance}
                onChange={(event) => update("traditional_significance", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Suitable for</span>
              <textarea
                rows={2}
                value={draft.suitable_for}
                onChange={(event) => update("suitable_for", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Inclusions (comma separated)</span>
              <input
                value={draft.inclusions}
                onChange={(event) => update("inclusions", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">What the customer receives</span>
              <textarea
                rows={2}
                value={draft.what_customer_receives}
                onChange={(event) => update("what_customer_receives", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Proof policy</span>
              <textarea
                rows={2}
                value={draft.proof_policy}
                onChange={(event) => update("proof_policy", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Image URL</span>
              <input
                type="url"
                value={draft.image_url}
                onChange={(event) => update("image_url", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Gallery image URLs (comma separated)</span>
              <input
                value={draft.gallery}
                onChange={(event) => update("gallery", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Sort order</span>
              <input
                type="number"
                step="1"
                value={draft.sort_order}
                onChange={(event) => update("sort_order", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Customer disclaimer</span>
              <textarea
                rows={2}
                value={draft.disclaimer}
                onChange={(event) => update("disclaimer", event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <div className="flex flex-wrap gap-6 text-sm sm:col-span-2">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={draft.is_active}
                  onChange={(event) => update("is_active", event.target.checked)}
                />
                Published
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={draft.is_ujjain_special}
                  onChange={(event) => update("is_ujjain_special", event.target.checked)}
                />
                Ujjain special
              </label>
            </div>
            <div className="flex gap-3 sm:col-span-2">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : editingSlug ? "Save changes" : "Create service"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setFormOpen(false);
                  setFormError(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        </section>
      ) : null}

      <section className="surface-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-serif text-xl">All Pooja services</h2>
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search services"
            aria-label="Search Pooja services"
            className="rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
          />
        </div>

        {services.isPending ? <LoadingState label="Loading Pooja services…" /> : null}
        {services.isError ? (
          <ErrorState
            message="Pooja services could not be loaded."
            onRetry={() => services.refetch()}
          />
        ) : null}
        {services.data && visibleServices.length === 0 ? (
          <EmptyState
            title={search ? "No matching services" : "No Pooja services"}
            hint={search ? "Try a different search." : "Create a service to show it to customers."}
          />
        ) : null}
        {visibleServices.length > 0 ? (
          <div className="mt-4 divide-y divide-soft-beige">
            {visibleServices.map((service) => (
              <div
                key={service.id}
                className="flex flex-wrap items-center gap-3 py-4 text-sm"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-maroon">{service.name}</p>
                  <p className="text-xs text-warm-grey">
                    {service.category.name} · {service.duration_text || "Duration not set"} ·{" "}
                    {service.is_active ? "Published" : "Hidden"}
                  </p>
                </div>
                <span className="font-medium">{formatINR(service.effective_price)}</span>
                <Link
                  to={`/pooja/${service.slug}`}
                  className="text-xs text-burgundy underline"
                >
                  View
                </Link>
                <button
                  type="button"
                  onClick={() => void startEdit(service.slug)}
                  className="text-xs text-burgundy underline"
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => void remove(service)}
                  className="text-xs text-burgundy underline"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}
