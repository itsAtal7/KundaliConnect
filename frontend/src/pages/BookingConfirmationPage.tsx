import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useLocation, useParams } from "react-router-dom";

import { Button, ButtonLink } from "@/components/ui/Button";
import { useConfirm } from "@/components/ui/ConfirmDialog";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import {
  api,
  apiErrorMessage,
  type BookingDetail,
  type Envelope,
  type Slot,
} from "@/lib/api";
import { formatINR } from "@/lib/format";

const STATUS_LABELS: Record<string, string> = {
  PENDING_PAYMENT: "Awaiting payment",
  CONFIRMED: "Confirmed",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  RESCHEDULED: "Rescheduled",
  NO_SHOW: "No show",
  REFUNDED: "Refunded",
};

const MODE_LABELS: Record<string, string> = {
  VIDEO: "Video call",
  PHONE: "Phone call",
  REPORT: "Written report",
};

function istDate(daysAhead: number): string {
  return new Date(Date.now() + daysAhead * 86_400_000).toLocaleDateString("en-CA", {
    timeZone: "Asia/Kolkata",
  });
}

export function BookingConfirmationPage() {
  const confirm = useConfirm();
  const toast = useToast();
  const { id = "" } = useParams();
  const location = useLocation();
  const paymentMessage = (location.state as { paymentMessage?: string } | null)
    ?.paymentMessage;
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [rescheduleOpen, setRescheduleOpen] = useState(false);
  const [rescheduleDate, setRescheduleDate] = useState(istDate(1));
  const [selectedSlot, setSelectedSlot] = useState<string | null>(null);
  const [rescheduling, setRescheduling] = useState(false);
  const [uploading, setUploading] = useState(false);

  const booking = useQuery({
    queryKey: ["booking", id],
    queryFn: async () => {
      const response = await api.get<Envelope<BookingDetail>>(`/bookings/${id}/`);
      return response.data.data;
    },
    retry: false,
  });

  const slots = useQuery({
    queryKey: [
      "reschedule-slots",
      booking.data?.astrologer.slug,
      booking.data?.service_id,
      rescheduleDate,
    ],
    enabled: rescheduleOpen && Boolean(booking.data?.service_id),
    queryFn: async () => {
      const response = await api.get<Envelope<{ slots: Slot[]; timezone: string }>>(
        `/astrologers/${booking.data?.astrologer.slug}/slots/`,
        { params: { service: booking.data?.service_id, date: rescheduleDate } },
      );
      return response.data.data;
    },
  });

  async function cancelBooking() {
    if (!booking.data) return;
    const ok = await confirm({
      title: "Cancel this consultation?",
      message: "The slot will be released for other customers.",
      confirmLabel: "Cancel booking",
      cancelLabel: "Keep booking",
      tone: "danger",
    });
    if (!ok) return;
    setCancelling(true);
    setError(null);
    try {
      await api.post(`/bookings/${id}/cancel/`, { reason: "Cancelled by customer" });
      await booking.refetch();
      toast.success("Consultation cancelled. The slot is now free.");
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCancelling(false);
    }
  }

  async function submitReschedule() {
    if (!selectedSlot) return;
    setRescheduling(true);
    setError(null);
    setNotice(null);
    try {
      await api.post(`/bookings/${id}/reschedule/`, { new_slot_id: selectedSlot });
      await booking.refetch();
      setNotice("Your consultation has been rescheduled. The new time is shown above.");
      setRescheduleOpen(false);
      setSelectedSlot(null);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setRescheduling(false);
    }
  }

  async function uploadReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("report") as HTMLInputElement | null;
    const file = input?.files?.[0];
    if (!file) {
      setError("Choose a PDF file first.");
      return;
    }
    const form = new FormData();
    form.append("file", file);
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      await api.post(`/bookings/${id}/report/`, form);
      await booking.refetch();
      setNotice("Report uploaded. The booking is marked complete and the customer is notified.");
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setUploading(false);
    }
  }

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
        <ErrorState message="This booking could not be loaded." />
        <div className="mt-6 text-center">
          <ButtonLink to="/astrologers" variant="ghost">
            Back to astrologers
          </ButtonLink>
        </div>
      </div>
    );
  }

  const data = booking.data;
  const canCancel = ["PENDING_PAYMENT", "CONFIRMED"].includes(data.status);

  return (
    <div className="container-page py-12">
      <div className="mx-auto max-w-3xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Booking</p>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <h1 className="font-serif text-3xl sm:text-4xl">{data.booking_number}</h1>
          <span className="rounded-full border border-gold/50 bg-cream px-3 py-1 text-xs font-medium text-maroon">
            {STATUS_LABELS[data.status] ?? data.status}
          </span>
        </div>
        <p className="mt-2 text-sm text-brown/80">
          {data.service_title_snapshot} with {data.astrologer.display_name}
        </p>

        {paymentMessage ? (
          <p className="mt-5 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
            {paymentMessage}
          </p>
        ) : null}

        {error ? (
          <p role="alert" className="mt-5 rounded-md border border-burgundy/30 bg-burgundy/5 px-4 py-3 text-sm text-burgundy">
            {error}
          </p>
        ) : null}

        {notice ? (
          <p className="mt-5 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
            {notice}
          </p>
        ) : null}

        <section className="surface-card mt-6 p-6">
          <h2 className="font-serif text-xl">Appointment</h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
              <dt className="text-warm-grey">Date and time</dt>
              <dd>
                {data.starts_at_ist} <span className="text-warm-grey">IST</span>
              </dd>
            </div>
            <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
              <dt className="text-warm-grey">Mode</dt>
              <dd>{MODE_LABELS[data.mode] ?? data.mode}</dd>
            </div>
            <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
              <dt className="text-warm-grey">Category</dt>
              <dd>{data.category_name_snapshot}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-warm-grey">Contact</dt>
              <dd className="text-right">
                {data.contact_name}
                <br />
                <span className="text-warm-grey">{data.contact_email}</span>
              </dd>
            </div>
          </dl>
        </section>

        <section className="surface-card mt-4 p-6">
          <h2 className="font-serif text-xl">Payment</h2>
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-warm-grey">Astrologer fee</dt>
              <dd>{formatINR(data.astrologer_price_snapshot)}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-warm-grey">Platform fee</dt>
              <dd>{formatINR(data.platform_fee_snapshot)}</dd>
            </div>
            <div className="flex justify-between gap-4 border-t border-soft-beige/60 pt-2 font-medium text-maroon">
              <dt>Total</dt>
              <dd>{formatINR(data.total_amount)}</dd>
            </div>
            <div className="flex justify-between gap-4 pt-2">
              <dt className="text-warm-grey">Payment status</dt>
              <dd>{data.payment_status ?? "No payment yet"}</dd>
            </div>
          </dl>
          {data.status === "PENDING_PAYMENT" && data.hold_expires_at ? (
            <p className="mt-4 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
              This slot is held until{" "}
              {new Date(data.hold_expires_at).toLocaleString("en-IN", {
                timeZone: "Asia/Kolkata",
                dateStyle: "medium",
                timeStyle: "short",
              })}{" "}
              IST. After that it is released for other seekers.
            </p>
          ) : null}
        </section>

        {data.preparation_instructions_snapshot ? (
          <section className="surface-card mt-4 p-6">
            <h2 className="font-serif text-xl">Preparation</h2>
            <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-brown/80">
              {data.preparation_instructions_snapshot}
            </p>
          </section>
        ) : null}

        {data.meeting_link ? (
          <section className="surface-card mt-4 p-6">
            <h2 className="font-serif text-xl">Meeting link</h2>
            <a
              href={data.meeting_link}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 inline-flex text-sm text-burgundy underline decoration-gold/60 underline-offset-4"
            >
              Join the consultation
            </a>
          </section>
        ) : null}

        {data.report_available && data.report_download_url ? (
          <section className="surface-card mt-4 p-6">
            <h2 className="font-serif text-xl">Your report</h2>
            <p className="mt-2 text-sm text-brown/80">
              The written report for this consultation is ready.
            </p>
            <a
              href={data.report_download_url}
              className="mt-3 inline-flex rounded-md border border-gold/60 bg-cream px-4 py-2 text-sm font-medium text-maroon hover:bg-cream/70"
            >
              Download report (PDF)
            </a>
          </section>
        ) : null}

        {data.viewer_can_manage && data.mode === "REPORT" ? (
          <section className="surface-card mt-4 p-6">
            <h2 className="font-serif text-xl">Upload report</h2>
            <p className="mt-2 text-sm text-brown/80">
              Attach the finished reading as a PDF (maximum 10 MB). Uploading marks the
              booking complete and emails the customer a download link.
            </p>
            <form className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center" onSubmit={uploadReport}>
              <input
                name="report"
                type="file"
                accept="application/pdf,.pdf"
                className="block w-full text-sm text-brown/80 file:mr-3 file:rounded-md file:border-0 file:bg-cream file:px-3 file:py-2 file:text-sm file:font-medium file:text-maroon"
                required
              />
              <Button type="submit" disabled={uploading}>
                {uploading ? "Uploading…" : data.report_available ? "Replace report" : "Upload report"}
              </Button>
            </form>
          </section>
        ) : null}

        {data.viewer_can_reschedule ? (
          <section className="surface-card mt-4 p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-serif text-xl">Need a different time?</h2>
                <p className="mt-1 text-sm text-brown/80">
                  Rescheduling is free and available up to 24 hours before the consultation.
                  {data.reschedule_count > 0
                    ? ` Already rescheduled ${data.reschedule_count} of 2 times.`
                    : null}
                </p>
              </div>
              <Button variant="ghost" onClick={() => setRescheduleOpen((open) => !open)}>
                {rescheduleOpen ? "Close" : "Reschedule"}
              </Button>
            </div>

            {rescheduleOpen ? (
              <div className="mt-4 border-t border-soft-beige/60 pt-4">
                <label className="text-sm text-warm-grey" htmlFor="reschedule-date">
                  New date (IST)
                </label>
                <input
                  id="reschedule-date"
                  type="date"
                  min={istDate(0)}
                  value={rescheduleDate}
                  onChange={(event) => {
                    setRescheduleDate(event.target.value);
                    setSelectedSlot(null);
                  }}
                  className="mt-1 block rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
                />

                {slots.isPending ? (
                  <p className="mt-4 text-sm text-warm-grey">Checking availability…</p>
                ) : null}
                {slots.isError ? (
                  <p className="mt-4 text-sm text-burgundy">
                    Availability could not be loaded. Choose another date.
                  </p>
                ) : null}
                {slots.data && slots.data.slots.length === 0 ? (
                  <p className="mt-4 text-sm text-warm-grey">
                    No open slots on this date. Try another day.
                  </p>
                ) : null}
                {slots.data && slots.data.slots.length > 0 ? (
                  <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {slots.data.slots.map((slot) => (
                      <button
                        key={slot.id}
                        type="button"
                        onClick={() => setSelectedSlot(slot.id)}
                        className={
                          selectedSlot === slot.id
                            ? "rounded-md border border-maroon bg-maroon px-3 py-2 text-sm text-cream"
                            : "rounded-md border border-soft-beige bg-white px-3 py-2 text-sm text-brown/80 hover:border-gold"
                        }
                      >
                        {slot.label}
                      </button>
                    ))}
                  </div>
                ) : null}

                <div className="mt-4">
                  <Button onClick={submitReschedule} disabled={!selectedSlot || rescheduling}>
                    {rescheduling ? "Rescheduling…" : "Confirm new time"}
                  </Button>
                </div>
              </div>
            ) : null}
          </section>
        ) : null}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <ButtonLink to="/astrologers" variant="ghost">
            Book another consultation
          </ButtonLink>
          {canCancel ? (
            <Button variant="ghost" onClick={cancelBooking} disabled={cancelling}>
              {cancelling ? "Cancelling…" : "Cancel booking"}
            </Button>
          ) : null}
        </div>

        <p className="mt-6 text-xs text-warm-grey">
          Need help?{" "}
          <Link to="/contact" className="text-burgundy underline">
            Contact support
          </Link>{" "}
          with your booking number.
        </p>
      </div>
    </div>
  );
}
