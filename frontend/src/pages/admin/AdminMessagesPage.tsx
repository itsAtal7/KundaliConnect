import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface Enquiry {
  id: string;
  name: string;
  phone: string;
  email: string;
  purpose_label: string;
  message: string;
  status: string;
  status_label: string;
  response: string;
  created_at: string;
}

const STATUSES = [
  { value: "", label: "all" },
  { value: "NEW", label: "new" },
  { value: "IN_PROGRESS", label: "in progress" },
  { value: "RESOLVED", label: "resolved" },
  { value: "SPAM", label: "spam" },
];

export function AdminMessagesPage() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<Enquiry | null>(null);
  const [draftStatus, setDraftStatus] = useState("NEW");
  const [response, setResponse] = useState("");
  const [error, setError] = useState<string | null>(null);

  const enquiries = useQuery({
    queryKey: ["admin-enquiries", status],
    queryFn: async () => {
      const response = await api.get<Envelope<Enquiry[]>>("/admin/contact-enquiries/", {
        params: { status: status || undefined, page_size: 50 },
      });
      return response.data.data;
    },
  });

  function open(enquiry: Enquiry) {
    setSelected(enquiry);
    setDraftStatus(enquiry.status);
    setResponse(enquiry.response);
    setError(null);
  }

  const save = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      await api.patch(`/admin/contact-enquiries/${selected.id}/`, {
        status: draftStatus,
        response,
      });
    },
    onSuccess: async () => {
      setError(null);
      setSelected(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-enquiries"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Support</p>
        <h1 className="mt-2 font-serif text-3xl">Messages</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Contact form enquiries. Move each message through new, in progress and resolved.
        </p>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        {STATUSES.map((option) => (
          <button
            key={option.value || "all"}
            type="button"
            onClick={() => setStatus(option.value)}
            className={`rounded-full border px-3 py-1 text-sm capitalize ${
              status === option.value
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {option.label}
          </button>
        ))}
      </div>

      {enquiries.isPending ? <LoadingState label="Loading messages…" /> : null}
      {enquiries.isError ? (
        <ErrorState
          message="Messages could not be loaded."
          onRetry={() => enquiries.refetch()}
        />
      ) : null}
      {enquiries.data && enquiries.data.length === 0 ? (
        <EmptyState title="No messages" hint="New contact enquiries appear here." />
      ) : null}

      {enquiries.data && enquiries.data.length > 0 ? (
        <div className="surface-card divide-y divide-soft-beige">
          {enquiries.data.map((enquiry) => (
            <button
              key={enquiry.id}
              type="button"
              onClick={() => open(enquiry)}
              className="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left text-sm hover:bg-cream/60"
            >
              <span className="w-40 font-medium">{enquiry.name}</span>
              <span className="text-warm-grey">{enquiry.purpose_label}</span>
              <span className="min-w-[200px] flex-1 truncate text-brown/80">
                {enquiry.message}
              </span>
              <span className="rounded-full border border-soft-beige px-2 py-0.5 text-xs capitalize">
                {enquiry.status_label.toLowerCase()}
              </span>
              <span className="text-xs text-warm-grey">
                {new Date(enquiry.created_at).toLocaleDateString("en-IN")}
              </span>
            </button>
          ))}
        </div>
      ) : null}

      {selected ? (
        <section className="surface-card space-y-4 p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-2xl">{selected.name}</h2>
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="text-sm text-burgundy underline"
            >
              Close
            </button>
          </div>
          <p className="text-sm text-warm-grey">
            {selected.email} · {selected.phone} · {selected.purpose_label}
          </p>
          <p className="whitespace-pre-line text-sm text-brown/80">{selected.message}</p>

          <div className="grid gap-3 sm:grid-cols-[200px_1fr]">
            <label className="text-sm">
              <span className="block text-warm-grey">Status</span>
              <select
                value={draftStatus}
                onChange={(event) => setDraftStatus(event.target.value)}
                className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
              >
                {STATUSES.filter((option) => option.value).map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              <span className="block text-warm-grey">Reply note (kept internally)</span>
              <textarea
                rows={3}
                value={response}
                onChange={(event) => setResponse(event.target.value)}
                className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
          </div>
          {error ? (
            <p role="alert" className="text-sm text-red-800">
              {error}
            </p>
          ) : null}
          <Button disabled={save.isPending} onClick={() => save.mutate()}>
            Save message
          </Button>
        </section>
      ) : null}
    </div>
  );
}
