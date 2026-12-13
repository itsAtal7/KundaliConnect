import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface ReviewRow {
  id: string;
  product?: { id: string; name: string; slug: string };
  astrologer?: { id: string; display_name: string; slug: string };
  order_number?: string;
  rating: number;
  title: string;
  body: string;
  reviewer_name: string;
  status: string;
  moderator_note: string;
  created_at: string;
  moderated_at: string | null;
}

const STATUSES = ["PENDING", "APPROVED", "REJECTED"];

export function AdminReviewsPage() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState("PENDING");
  const [reviewType, setReviewType] = useState<"product" | "astrologer">("product");
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const reviews = useQuery({
    queryKey: ["admin-reviews", reviewType, status],
    queryFn: async () => {
      const path = reviewType === "product" ? "/admin/reviews/" : "/astrologer/reviews/";
      const response = await api.get<Envelope<ReviewRow[]>>(path, {
        params: { status, page_size: 50 },
      });
      return response.data.data;
    },
  });

  const moderate = useMutation({
    mutationFn: async ({ review, outcome }: { review: ReviewRow; outcome: string }) => {
      const path =
        reviewType === "product" ? "/admin/reviews/" : "/astrologer/reviews/";
      await api.post(`${path}${review.id}/moderate/`, {
        status: outcome,
        note: notes[review.id] ?? "",
      });
    },
    onSuccess: async () => {
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-reviews"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Catalogue</p>
        <h1 className="mt-2 font-serif text-3xl">Review moderation</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Approve reviews to show them to guest visitors, or reject them to keep them private.
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        {(["product", "astrologer"] as const).map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setReviewType(value)}
            className={`rounded-full border px-3 py-1 text-sm capitalize ${
              reviewType === value
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {value} reviews
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {STATUSES.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setStatus(value)}
            className={`rounded-full border px-3 py-1 text-sm capitalize ${
              status === value
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {value.toLowerCase()}
          </button>
        ))}
      </div>

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {reviews.isPending ? <LoadingState label="Loading reviews…" /> : null}
      {reviews.isError ? (
        <ErrorState message="Reviews could not be loaded." onRetry={() => reviews.refetch()} />
      ) : null}
      {reviews.data && reviews.data.length === 0 ? (
        <EmptyState title="No reviews here" hint="Nothing matches this filter right now." />
      ) : null}

      <div className="space-y-4">
        {(reviews.data ?? []).map((review) => (
          <article key={review.id} className="surface-card p-5">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="font-medium">
                {review.product?.name ?? review.astrologer?.display_name}
              </span>
              <span className="text-gold">{"★".repeat(review.rating)}</span>
              {review.order_number ? (
                <span className="text-warm-grey">Order {review.order_number}</span>
              ) : null}
              <span className="ml-auto text-xs uppercase tracking-wide text-warm-grey">
                {review.status}
              </span>
            </div>
            <p className="mt-2 font-serif text-lg">{review.title || "Customer review"}</p>
            <p className="mt-1 text-sm text-brown/80">{review.body}</p>
            <p className="mt-2 text-xs text-warm-grey">
              {review.reviewer_name} · {new Date(review.created_at).toLocaleDateString("en-IN")}
            </p>

            {review.status === "PENDING" ? (
              <div className="mt-4 flex flex-wrap items-end gap-3">
                <label className="flex-1 text-sm">
                  <span className="block text-warm-grey">Note (optional)</span>
                  <input
                    value={notes[review.id] ?? ""}
                    onChange={(event) =>
                      setNotes((current) => ({ ...current, [review.id]: event.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <Button
                  disabled={moderate.isPending}
                  onClick={() => moderate.mutate({ review, outcome: "APPROVED" })}
                >
                  Approve
                </Button>
                <Button
                  variant="ghost"
                  disabled={moderate.isPending}
                  onClick={() => moderate.mutate({ review, outcome: "REJECTED" })}
                >
                  Reject
                </Button>
              </div>
            ) : review.moderator_note ? (
              <p className="mt-3 text-xs text-warm-grey">Note: {review.moderator_note}</p>
            ) : null}
          </article>
        ))}
      </div>
    </div>
  );
}
