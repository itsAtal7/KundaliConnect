import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { formatINR } from "@/lib/format";
import {
  api,
  apiErrorMessage,
  type ConsultationCategory,
  type ConsultationService,
  type Envelope,
} from "@/lib/api";

const EMPTY_FORM = {
  title: "",
  category: "",
  mode: "VIDEO",
  duration_minutes: "30",
  price: "",
  description: "",
};

const MODES = [
  { value: "VIDEO", label: "Video call" },
  { value: "PHONE", label: "Phone call" },
  { value: "REPORT", label: "Written report" },
];

/** Astrologer portal: manage the consultations and fees shown on the profile. */
export function AstrologerConsultationServicesPage() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const toast = useToast();
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingSlug, setEditingSlug] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const categories = useQuery({
    queryKey: ["consultation-categories"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConsultationCategory[]>>(
        "/consultation-categories/",
      );
      return response.data.data;
    },
  });

  const mine = useQuery({
    queryKey: ["astrologer-consultation-services"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConsultationService[]>>("/consultations/", {
        params: { mine: 1, page_size: 100 },
      });
      return response.data.data;
    },
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["astrologer-consultation-services"] });
    void queryClient.invalidateQueries({ queryKey: ["astrologer-fee-services"] });
    void queryClient.invalidateQueries({ queryKey: ["astrologer"] });
  }

  function payload() {
    return {
      category: form.category,
      title: form.title,
      description: form.description,
      mode: form.mode,
      duration_minutes: Number(form.duration_minutes),
      price: form.price,
      is_active: true,
    };
  }

  const save = useMutation({
    mutationFn: async () => {
      if (editingSlug) {
        await api.patch(`/consultations/${editingSlug}/`, payload());
        return "Consultation updated.";
      }
      await api.post("/consultations/", payload());
      return "Consultation added. Customers can now book it with you.";
    },
    onSuccess: (message) => {
      setForm(EMPTY_FORM);
      setEditingSlug(null);
      setError(null);
      toast.success(message);
      invalidate();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const toggleActive = useMutation({
    mutationFn: async (item: ConsultationService) => {
      await api.patch(`/consultations/${item.slug}/`, { is_active: !item.is_active });
      return item.is_active ? "Consultation paused." : "Consultation is live again.";
    },
    onSuccess: (message) => {
      toast.success(message);
      invalidate();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const remove = useMutation({
    mutationFn: async (slug: string) => {
      await api.delete(`/consultations/${slug}/`);
    },
    onSuccess: () => {
      setError(null);
      toast.success("Consultation removed.");
      invalidate();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  function update(key: keyof typeof EMPTY_FORM, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!form.title.trim() || !form.category || !form.price) {
      setError("Add a title, a category and your fee.");
      return;
    }
    save.mutate();
  }

  function startEdit(item: ConsultationService) {
    setError(null);
    setEditingSlug(item.slug);
    setForm({
      title: item.title,
      category: item.category.id,
      mode: item.mode,
      duration_minutes: String(item.duration_minutes),
      price: item.price,
      description: item.description,
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function confirmRemove(item: ConsultationService) {
    const answer = await confirm({
      title: "Remove this consultation?",
      message: `${item.title} will be removed from your profile. Existing bookings are not changed.`,
      confirmLabel: "Remove",
      tone: "danger",
    });
    if (answer) remove.mutate(item.slug);
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Consultations</p>
        <h1 className="mt-2 font-serif text-3xl">Your consultation services</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Add the consultations you offer and the fee you charge. Customers see them on your
          public profile and can book a slot.
        </p>
      </header>

      {error ? (
        <p role="alert" className="text-sm text-burgundy">
          {error}
        </p>
      ) : null}

      <section className="surface-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-serif text-xl">
            {editingSlug ? "Edit consultation" : "Add a consultation"}
          </h2>
          {editingSlug ? (
            <button
              type="button"
              className="text-xs text-burgundy underline"
              onClick={() => {
                setEditingSlug(null);
                setForm(EMPTY_FORM);
                setError(null);
              }}
            >
              Cancel edit
            </button>
          ) : null}
        </div>
        <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={submit}>
          <label className="flex flex-col gap-1 text-sm sm:col-span-2">
            <span className="text-warm-grey">Title</span>
            <input
              required
              value={form.title}
              onChange={(event) => update("title", event.target.value)}
              placeholder="Full kundali reading"
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Category</span>
            <select
              required
              value={form.category}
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
            <span className="text-warm-grey">Mode</span>
            <select
              value={form.mode}
              onChange={(event) => update("mode", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            >
              {MODES.map((mode) => (
                <option key={mode.value} value={mode.value}>
                  {mode.label}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Duration (minutes)</span>
            <input
              type="number"
              min={15}
              max={180}
              value={form.duration_minutes}
              onChange={(event) => update("duration_minutes", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Your fee (INR)</span>
            <input
              required
              type="number"
              min={1}
              step="1"
              value={form.price}
              onChange={(event) => update("price", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm sm:col-span-2">
            <span className="text-warm-grey">Description (optional)</span>
            <textarea
              rows={2}
              value={form.description}
              onChange={(event) => update("description", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>
          <div className="sm:col-span-2">
            <Button type="submit" disabled={save.isPending}>
              {save.isPending
                ? "Saving…"
                : editingSlug
                  ? "Save changes"
                  : "Add consultation"}
            </Button>
          </div>
        </form>
      </section>

      <section className="surface-card p-5">
        <h2 className="font-serif text-xl">Your consultation list</h2>
        <p className="mt-1 text-sm text-warm-grey">
          Pause a consultation to hide it from your profile without deleting it.
        </p>
        {mine.isPending ? <LoadingState label="Loading your consultations…" /> : null}
        {mine.isError ? (
          <ErrorState
            message="Your consultations could not be loaded."
            onRetry={() => mine.refetch()}
          />
        ) : null}
        {mine.data && mine.data.length === 0 ? (
          <EmptyState
            title="No consultations yet"
            hint="Add your first consultation above so customers can book you."
          />
        ) : null}
        {mine.data && mine.data.length > 0 ? (
          <div className="mt-4 divide-y divide-soft-beige">
            {mine.data.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 font-medium text-maroon">
                    {item.title}
                    {!item.is_active ? (
                      <span className="rounded-full bg-cream px-2 py-0.5 text-[10px] font-normal uppercase tracking-wide text-warm-grey">
                        Paused
                      </span>
                    ) : null}
                  </p>
                  <p className="text-xs text-warm-grey">
                    {item.category.name} ·{" "}
                    {MODES.find((mode) => mode.value === item.mode)?.label ?? item.mode} ·{" "}
                    {item.duration_minutes} min
                  </p>
                </div>
                <span className="font-medium">{formatINR(item.price)}</span>
                <button
                  type="button"
                  onClick={() => startEdit(item)}
                  className="text-xs text-burgundy underline"
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => toggleActive.mutate(item)}
                  disabled={toggleActive.isPending}
                  className="text-xs text-burgundy underline"
                >
                  {item.is_active ? "Pause" : "Activate"}
                </button>
                <button
                  type="button"
                  onClick={() => void confirmRemove(item)}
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
