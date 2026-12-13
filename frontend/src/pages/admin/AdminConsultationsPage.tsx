import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";

const STATUS_LABELS: Record<string, string> = {
  PENDING_PAYMENT: "Pending payment",
  CONFIRMED: "Confirmed",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  RESCHEDULED: "Rescheduled",
  NO_SHOW: "No show",
  REFUNDED: "Refunded",
};

const NEXT_STATUS: Record<string, string[]> = {
  PENDING_PAYMENT: ["CANCELLED"],
  CONFIRMED: ["IN_PROGRESS", "COMPLETED", "NO_SHOW", "CANCELLED"],
  RESCHEDULED: ["CONFIRMED", "CANCELLED"],
  IN_PROGRESS: ["COMPLETED", "NO_SHOW"],
};

const FILTERS = [
  "",
  "PENDING_PAYMENT",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
  "RESCHEDULED",
  "CANCELLED",
  "NO_SHOW",
];

function statusLabel(value: string): string {
  return STATUS_LABELS[value] ?? value.replace(/_/g, " ").toLowerCase();
}

function statusTone(value: string): "gold" | "success" | "danger" | "muted" | "burgundy" {
  if (value === "COMPLETED") return "success";
  if (value === "CANCELLED" || value === "NO_SHOW") return "danger";
  if (value === "CONFIRMED" || value === "IN_PROGRESS") return "burgundy";
  if (value === "PENDING_PAYMENT") return "gold";
  return "muted";
}

interface BookingRow {
  id: string;
  booking_number: string;
  status: string;
  service_title_snapshot: string;
  category_name_snapshot: string;
  mode: string;
  starts_at: string;
  starts_at_ist: string;
  total_amount: string;
  currency: string;
  astrologer: { display_name?: string | null; slug?: string } | null;
  payment_status: string | null;
  created_at: string;
}

interface BookingFull extends BookingRow {
  contact_name: string;
  contact_email: string;
  contact_whatsapp: string;
  meeting_link: string;
  viewer_can_manage: boolean;
  report_available: boolean;
  cancel_reason: string;
  reschedule_count: number;
}

interface KundaliData {
  full_name: string;
  date_of_birth: string;
  time_of_birth: string | null;
  birth_time_unknown: boolean;
  birth_place: string;
  current_location: string;
  gender: string;
  questions: string;
}

export function AdminConsultationsPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [nextStatus, setNextStatus] = useState("");
  const [meetingLink, setMeetingLink] = useState("");
  const [showKundali, setShowKundali] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const bookings = useQuery({
    queryKey: ["admin-bookings", page, statusFilter],
    queryFn: async () => {
      const params: Record<string, string | number> = { page, page_size: 20 };
      if (statusFilter) params.status = statusFilter;
      const response = await api.get<Envelope<BookingRow[]>>("/bookings/", { params });
      return { items: response.data.data, meta: response.data.meta };
    },
  });

  const detail = useQuery({
    queryKey: ["admin-booking", selectedId],
    queryFn: async () => {
      const response = await api.get<Envelope<BookingFull>>(`/bookings/${selectedId}/`);
      return response.data.data;
    },
    enabled: Boolean(selectedId),
  });

  const kundali = useQuery({
    queryKey: ["admin-kundali", selectedId],
    queryFn: async () => {
      const response = await api.get<Envelope<KundaliData>>(`/bookings/${selectedId}/kundali/`);
      return response.data.data;
    },
    enabled: Boolean(selectedId) && showKundali,
    retry: 0,
  });

  useEffect(() => {
    if (detail.data) {
      setMeetingLink(detail.data.meeting_link ?? "");
    }
  }, [detail.data]);

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["admin-bookings"] });
    if (selectedId) {
      await queryClient.invalidateQueries({ queryKey: ["admin-booking", selectedId] });
    }
  }

  function openBooking(id: string) {
    setSelectedId(id);
    setNextStatus("");
    setShowKundali(false);
    setNotice(null);
    setActionError(null);
  }

  async function changeStatus(event: FormEvent) {
    event.preventDefault();
    if (!selectedId || !nextStatus) return;
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await api.post(`/bookings/${selectedId}/status/`, { status: nextStatus });
      setNotice(`Status changed to ${statusLabel(nextStatus)}.`);
      setNextStatus("");
      await refresh();
    } catch (error) {
      setActionError(apiErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function saveMeetingLink(event: FormEvent) {
    event.preventDefault();
    if (!selectedId) return;
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await api.post(`/bookings/${selectedId}/meeting-link/`, { meeting_link: meetingLink });
      setNotice("Meeting link saved.");
      await refresh();
    } catch (error) {
      setActionError(apiErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  const meta = bookings.data?.meta;
  const options = detail.data ? (NEXT_STATUS[detail.data.status] ?? []) : [];

  return (
    <div className="container-page py-10">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Consultations</p>
        <h1 className="mt-2 font-serif text-3xl">Consultation requests</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Open a request to read the contact details, birth details and to change its status.
        </p>
      </header>

      <div className="surface-card mt-6 flex flex-wrap items-end gap-3 p-4">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Status</span>
          <select
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value);
              setPage(1);
              setSelectedId(null);
            }}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          >
            {FILTERS.map((value) => (
              <option key={value || "all"} value={value}>
                {value ? statusLabel(value) : "All requests"}
              </option>
            ))}
          </select>
        </label>
        <Button variant="ghost" onClick={() => void bookings.refetch()}>
          Refresh
        </Button>
      </div>

      {bookings.isPending ? <LoadingState label="Loading requests…" /> : null}
      {bookings.isError ? (
        <ErrorState
          message={apiErrorMessage(bookings.error)}
          onRetry={() => bookings.refetch()}
        />
      ) : null}
      {bookings.data && bookings.data.items.length === 0 ? (
        <EmptyState title="No consultation requests" hint="New requests will appear here." />
      ) : null}

      {bookings.data && bookings.data.items.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-lg border border-soft-beige bg-white">
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="bg-cream text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3 font-medium">Booking</th>
                <th className="px-4 py-3 font-medium">Service</th>
                <th className="px-4 py-3 font-medium">Astrologer</th>
                <th className="px-4 py-3 font-medium">Starts (IST)</th>
                <th className="px-4 py-3 font-medium">Amount</th>
                <th className="px-4 py-3 font-medium">Payment</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {bookings.data.items.map((booking) => (
                <tr key={booking.id} className={booking.id === selectedId ? "bg-cream/60" : ""}>
                  <td className="px-4 py-3">
                    <p className="font-medium">{booking.booking_number}</p>
                    <p className="text-xs text-warm-grey">{booking.mode}</p>
                  </td>
                  <td className="px-4 py-3">
                    <p>{booking.service_title_snapshot}</p>
                    <p className="text-xs text-warm-grey">{booking.category_name_snapshot}</p>
                  </td>
                  <td className="px-4 py-3 text-warm-grey">
                    {booking.astrologer?.display_name ?? "—"}
                  </td>
                  <td className="px-4 py-3">{booking.starts_at_ist}</td>
                  <td className="px-4 py-3">{formatINR(booking.total_amount)}</td>
                  <td className="px-4 py-3 text-warm-grey">
                    {booking.payment_status ? statusLabel(booking.payment_status) : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={statusTone(booking.status)}>{statusLabel(booking.status)}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    <Button
                      variant="ghost"
                      className="px-3 py-1.5 text-xs"
                      onClick={() => openBooking(booking.id)}
                    >
                      Open
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {meta && meta.total_pages > 1 ? (
        <nav className="mt-8 flex items-center justify-center gap-4" aria-label="Pagination">
          <Button
            variant="ghost"
            disabled={meta.page <= 1}
            onClick={() => setPage((value) => Math.max(1, value - 1))}
          >
            Previous
          </Button>
          <span className="text-sm text-warm-grey">
            Page {meta.page} of {meta.total_pages}
          </span>
          <Button
            variant="ghost"
            disabled={meta.page >= meta.total_pages}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </Button>
        </nav>
      ) : null}

      {selectedId ? (
        <section className="surface-card mt-8 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-serif text-xl">
              {detail.data ? `Request ${detail.data.booking_number}` : "Request details"}
            </h2>
            <Button variant="ghost" onClick={() => setSelectedId(null)}>
              Close
            </Button>
          </div>

          {detail.isPending ? <LoadingState label="Loading request…" /> : null}
          {detail.isError ? (
            <ErrorState message={apiErrorMessage(detail.error)} onRetry={() => detail.refetch()} />
          ) : null}

          {detail.data ? (
            <>
              <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs uppercase tracking-wide text-warm-grey">Customer</dt>
                  <dd className="mt-1">{detail.data.contact_name}</dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-warm-grey">Email</dt>
                  <dd className="mt-1 break-all">{detail.data.contact_email}</dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-warm-grey">WhatsApp</dt>
                  <dd className="mt-1">{detail.data.contact_whatsapp}</dd>
                </div>
                <div>
                  <dt className="text-xs uppercase tracking-wide text-warm-grey">Status</dt>
                  <dd className="mt-1">
                    <Badge tone={statusTone(detail.data.status)}>
                      {statusLabel(detail.data.status)}
                    </Badge>
                  </dd>
                </div>
              </dl>

              {notice ? (
                <p className="mt-4 rounded-md border border-soft-beige bg-cream px-3 py-2 text-sm">
                  {notice}
                </p>
              ) : null}
              {actionError ? (
                <p
                  role="alert"
                  className="mt-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800"
                >
                  {actionError}
                </p>
              ) : null}

              {detail.data.viewer_can_manage ? (
                <div className="mt-6 grid gap-6 lg:grid-cols-2">
                  <form onSubmit={changeStatus} className="flex flex-col gap-2">
                    <label className="flex flex-col gap-1 text-sm">
                      <span className="text-warm-grey">Change status</span>
                      <select
                        value={nextStatus}
                        onChange={(event) => setNextStatus(event.target.value)}
                        className="rounded-md border border-soft-beige bg-white px-3 py-2"
                        disabled={options.length === 0}
                      >
                        <option value="">
                          {options.length === 0 ? "No change possible" : "Choose a status"}
                        </option>
                        {options.map((value) => (
                          <option key={value} value={value}>
                            {statusLabel(value)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <Button type="submit" disabled={busy || !nextStatus} className="self-start">
                      Update status
                    </Button>
                  </form>

                  <form onSubmit={saveMeetingLink} className="flex flex-col gap-2">
                    <label className="flex flex-col gap-1 text-sm">
                      <span className="text-warm-grey">Meeting link</span>
                      <input
                        type="url"
                        value={meetingLink}
                        onChange={(event) => setMeetingLink(event.target.value)}
                        placeholder="https://meet.example.com/…"
                        className="rounded-md border border-soft-beige bg-white px-3 py-2"
                      />
                    </label>
                    <Button type="submit" variant="ghost" disabled={busy} className="self-start">
                      Save link
                    </Button>
                  </form>
                </div>
              ) : (
                <p className="mt-4 rounded-md border border-soft-beige bg-cream px-3 py-2 text-sm text-warm-grey">
                  Only the assigned astrologer or a platform admin can change this request.
                </p>
              )}

              <div className="mt-6 border-t border-soft-beige pt-4">
                <Button variant="ghost" onClick={() => setShowKundali((value) => !value)}>
                  {showKundali ? "Hide birth details" : "Show birth details"}
                </Button>

                {showKundali && kundali.isPending ? <LoadingState label="Loading…" /> : null}
                {showKundali && kundali.isError ? (
                  <p className="mt-3 text-sm text-warm-grey">{apiErrorMessage(kundali.error)}</p>
                ) : null}
                {showKundali && kundali.data ? (
                  <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">Full name</dt>
                      <dd>{kundali.data.full_name}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">
                        Date of birth
                      </dt>
                      <dd>{kundali.data.date_of_birth}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">
                        Time of birth
                      </dt>
                      <dd>
                        {kundali.data.birth_time_unknown
                          ? "Not known"
                          : (kundali.data.time_of_birth ?? "—")}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">
                        Birth place
                      </dt>
                      <dd>{kundali.data.birth_place}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">
                        Current location
                      </dt>
                      <dd>{kundali.data.current_location || "—"}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase tracking-wide text-warm-grey">Questions</dt>
                      <dd className="whitespace-pre-line">{kundali.data.questions || "—"}</dd>
                    </div>
                  </dl>
                ) : null}
              </div>
            </>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
