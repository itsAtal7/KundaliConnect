import { useMutation, useQuery } from "@tanstack/react-query";
import { useLocation, useParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import {
  api,
  apiErrorMessage,
  type Envelope,
  type PoojaBookingDetail,
} from "@/lib/api";

const STATUS_LABELS: Record<string, string> = {
  PENDING_PAYMENT: "Pending payment",
  CONFIRMED: "Confirmed",
  SCHEDULED: "Scheduled",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  REFUNDED: "Refunded",
};

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    dateStyle: "medium",
  });
}

export function PoojaConfirmationPage() {
  const { id = "" } = useParams();
  const location = useLocation();
  const paymentMessage = (location.state as { paymentMessage?: string } | null)
    ?.paymentMessage;

  const booking = useQuery({
    queryKey: ["pooja-booking", id],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaBookingDetail>>(
        `/pooja-bookings/${id}/`,
      );
      return response.data.data;
    },
    retry: false,
  });

  const cancelBooking = useMutation({
    mutationFn: async () => {
      const response = await api.post<Envelope<PoojaBookingDetail>>(
        `/pooja-bookings/${id}/cancel/`,
        { reason: "Cancelled by customer" },
      );
      return response.data.data;
    },
    onSuccess: () => booking.refetch(),
  });

  if (booking.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading your booking…" />
      </div>
    );
  }
  if (booking.isError || !booking.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message="This pooja booking could not be found." />
      </div>
    );
  }

  const data = booking.data;

  return (
    <div className="container-page max-w-3xl py-12">
      <p className="text-xs uppercase tracking-[0.2em] text-gold">Pooja booking</p>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="font-serif text-3xl">{data.booking_number}</h1>
        <span className="rounded-full border border-gold/50 bg-cream px-3 py-1 text-xs uppercase tracking-wide text-brown">
          {STATUS_LABELS[data.status] ?? data.status}
        </span>
      </div>
      <p className="mt-2 text-sm text-brown/80">
        {data.service_name_snapshot} · {data.category_name_snapshot}
      </p>

      {paymentMessage ? (
        <p className="mt-4 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
          {paymentMessage}
        </p>
      ) : null}
      {cancelBooking.isError ? (
        <p className="mt-4 rounded-md border border-burgundy/30 bg-burgundy/5 px-4 py-3 text-sm text-burgundy">
          {apiErrorMessage(cancelBooking.error)}
        </p>
      ) : null}

      <section className="surface-card mt-6 p-6">
        <h2 className="font-serif text-xl">Appointment</h2>
        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex flex-wrap justify-between gap-2 border-b border-soft-beige/60 pb-2">
            <dt className="text-warm-grey">Preferred date</dt>
            <dd>{formatDate(data.preferred_date)}</dd>
          </div>
          <div className="flex flex-wrap justify-between gap-2 border-b border-soft-beige/60 pb-2">
            <dt className="text-warm-grey">Confirmed muhurat date</dt>
            <dd>{data.confirmed_date ? formatDate(data.confirmed_date) : "Not confirmed yet"}</dd>
          </div>
          <div className="flex flex-wrap justify-between gap-2 border-b border-soft-beige/60 pb-2">
            <dt className="text-warm-grey">Venue</dt>
            <dd>{data.venue || "Confirmed with you"}</dd>
          </div>
          <div className="flex flex-wrap justify-between gap-2 border-b border-soft-beige/60 pb-2">
            <dt className="text-warm-grey">Sankalp</dt>
            <dd>
              {data.sankalp.devotee_name}
              {data.sankalp.gotra ? ` · ${data.sankalp.gotra}` : ""}
            </dd>
          </div>
          {data.assigned_astrologer ? (
            <div className="flex flex-wrap justify-between gap-2 border-b border-soft-beige/60 pb-2">
              <dt className="text-warm-grey">Practitioner</dt>
              <dd>{data.assigned_astrologer.display_name}</dd>
            </div>
          ) : null}
          <div className="flex flex-wrap justify-between gap-2">
            <dt className="text-warm-grey">Contact</dt>
            <dd className="text-right">
              {data.contact_name}
              <br />
              {data.contact_email}
            </dd>
          </div>
        </dl>
      </section>

      <section className="surface-card mt-4 p-6">
        <h2 className="font-serif text-xl">Payment</h2>
        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Astrologer price</dt>
            <dd>{formatINR(data.astrologer_price_snapshot)}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Platform fee</dt>
            <dd>{formatINR(data.platform_fee_snapshot)}</dd>
          </div>
          <div className="flex justify-between gap-2 border-t border-soft-beige/60 pt-2 font-medium text-maroon">
            <dt>Total</dt>
            <dd>{formatINR(data.total_amount)}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Payment status</dt>
            <dd>{data.payment_status ?? "No payment yet"}</dd>
          </div>
        </dl>
      </section>

      <section className="surface-card mt-4 p-6">
        <h2 className="font-serif text-xl">Updates and proof</h2>
        {data.updates.length === 0 ? (
          <p className="mt-3 text-sm text-warm-grey">
            Updates will appear here once the booking is confirmed and the pooja is performed.
          </p>
        ) : null}
        <ol className="mt-4 space-y-4">
          {data.updates.map((update) => (
            <li key={update.id} className="border-l-2 border-gold/50 pl-4">
              <p className="text-sm font-medium text-maroon">{update.title}</p>
              {update.note ? (
                <p className="mt-1 text-sm text-brown/80">{update.note}</p>
              ) : null}
              <p className="mt-1 text-xs text-warm-grey">
                {new Date(update.created_at).toLocaleString("en-IN", {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}{" "}
                · {update.created_by_name}
              </p>
              {update.proof_available && update.proof_download_url ? (
                <a
                  href={update.proof_download_url}
                  className="mt-2 inline-flex text-sm text-burgundy underline decoration-gold/60 underline-offset-4"
                >
                  Download proof
                  {update.proof_original_name ? ` (${update.proof_original_name})` : ""}
                </a>
              ) : null}
            </li>
          ))}
        </ol>
      </section>

      {data.viewer_can_cancel ? (
        <section className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-soft-beige bg-cream/60 p-5">
          <p className="text-sm text-brown/80">
            Need to cancel? Cancellations close 48 hours before the pooja date. If a payment
            was captured, our team contacts you about the refund.
          </p>
          <Button
            variant="ghost"
            onClick={() => cancelBooking.mutate()}
            disabled={cancelBooking.isPending}
          >
            {cancelBooking.isPending ? "Cancelling…" : "Cancel booking"}
          </Button>
        </section>
      ) : null}

      <p className="mt-6 rounded-md border border-gold/40 bg-cream px-4 py-3 text-xs text-brown/80">
        Pooja and Anushthan are traditional spiritual practices. They are not medical
        treatment and do not guarantee any outcome.
      </p>
    </div>
  );
}
