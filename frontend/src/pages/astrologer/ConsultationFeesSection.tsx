import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useConfirm } from "@/components/ui/ConfirmDialog";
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

/** Astrologer-owned consultation services and the fee charged for each. */
export function ConsultationFeesSection() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const toast = useToast();
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<string | null>(null);

  const profile = useQuery({
    queryKey: ["astrologer-self-profile"],
    queryFn: async () => {
      const response = await api.get<Envelope<{ id: string; slug: string }>>(
        "/astrologers/profile/",
      );
      return response.data.data;
    },
  });

  const services = useQuery({
    queryKey: ["astrologer-fee-services", profile.data?.slug],
    enabled: Boolean(profile.data?.slug),
    queryFn: async () => {
      const response = await api.get<Envelope<ConsultationService[]>>("/consultations/", {
        params: { astrologer: profile.data?.slug, page_size: 100 },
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

  const create = useMutation({
    mutationFn: async () => {
      await api.post("/consultations/", {
        title: form.title,
        category: form.category,
        mode: form.mode,
        duration_minutes: Number(form.duration_minutes),
        price: form.price,
        description: form.description,
        is_active: true,
      });
    },
    onSuccess: () => {
      setForm(EMPTY_FORM);
      setError(null);
      toast.success("Consultation and fee saved.");
      void queryClient.invalidateQueries({ queryKey: ["astrologer-fee-services"] });
      void queryClient.invalidateQueries({ queryKey: ["astrologer", profile.data?.slug] });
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
      void queryClient.invalidateQueries({ queryKey: ["astrologer-fee-services"] });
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
    create.mutate();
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
    <section className="surface-card p-5 text-sm">
      <h2 className="font-serif text-lg">Consultation services and fees</h2>
      <p className="mt-1 text-sm text-warm-grey">
        Set what you offer and the fee you charge. Customers see these on your profile.
      </p>

      {error ? (
        <p role="alert" className="mt-3 text-sm text-burgundy">
          {error}
        </p>
      ) : null}

      {services.isPending ? <LoadingState label="Loading your fees…" /> : null}
      {services.data && services.data.length === 0 ? (
        <EmptyState
          title="No consultation fees yet"
          hint="Add a consultation below so customers can book you."
        />
      ) : null}
      {services.data && services.data.length > 0 ? (
        <div className="mt-4 divide-y divide-soft-beige">
          {services.data.map((item) => (
            <div key={item.id} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium text-maroon">{item.title}</p>
                <p className="text-xs text-warm-grey">
                  {item.category.name} ·{" "}
                  {MODES.find((mode) => mode.value === item.mode)?.label ?? item.mode} ·{" "}
                  {item.duration_minutes} min
                </p>
              </div>
              <span className="font-medium">{formatINR(item.price)}</span>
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

      <form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={submit}>
        <label className="flex flex-col gap-1 sm:col-span-2">
          <span className="text-warm-grey">Title</span>
          <input
            required
            value={form.title}
            onChange={(event) => update("title", event.target.value)}
            placeholder="Full kundali reading"
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1">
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
        <label className="flex flex-col gap-1">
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
        <label className="flex flex-col gap-1">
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
        <label className="flex flex-col gap-1">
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
        <label className="flex flex-col gap-1 sm:col-span-2">
          <span className="text-warm-grey">Description (optional)</span>
          <textarea
            rows={2}
            value={form.description}
            onChange={(event) => update("description", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <div className="sm:col-span-2">
          <Button type="submit" disabled={create.isPending}>
            {create.isPending ? "Saving…" : "Save consultation fee"}
          </Button>
        </div>
      </form>
    </section>
  );
}
