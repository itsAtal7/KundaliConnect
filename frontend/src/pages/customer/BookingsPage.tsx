import { useQuery } from "@tanstack/react-query";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface BookingRow {
  id: string;
  booking_number: string;
  status: string;
  service_title_snapshot: string;
  category_name_snapshot: string;
  mode: string;
  starts_at: string;
  total_amount: string;
  payment_status: string;
  astrologer?: { display_name?: string } | null;
}

function useBookings() {
  return useQuery({
    queryKey: ["customer-bookings"],
    queryFn: async () => {
      const response = await api.get<Envelope<BookingRow[]>>("/bookings/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
  });
}

function when(value: string): string {
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function BookingTable({ rows, empty }: { rows: BookingRow[]; empty: string }) {
  if (rows.length === 0) {
    return <div className="surface-card p-6 text-sm text-warm-grey">{empty}</div>;
  }
  return (
    <div className="surface-card overflow-x-auto">
      <table className="w-full min-w-[680px] text-sm">
        <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
          <tr>
            <th className="px-4 py-3">Booking</th>
            <th className="px-4 py-3">Service</th>
            <th className="px-4 py-3">Astrologer</th>
            <th className="px-4 py-3">When</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3 text-right">Amount</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-soft-beige">
          {rows.map((booking) => (
            <tr key={booking.id}>
              <td className="px-4 py-3 font-medium">{booking.booking_number}</td>
              <td className="px-4 py-3">
                {booking.service_title_snapshot}
                <span className="block text-xs text-warm-grey">
                  {booking.category_name_snapshot} · {booking.mode}
                </span>
              </td>
              <td className="px-4 py-3">{booking.astrologer?.display_name ?? "—"}</td>
              <td className="px-4 py-3 text-warm-grey">{when(booking.starts_at)}</td>
              <td className="px-4 py-3 capitalize">
                {booking.status.replace(/_/g, " ").toLowerCase()}
                <span className="block text-xs text-warm-grey">
                  {booking.payment_status}
                </span>
              </td>
              <td className="px-4 py-3 text-right">{formatINR(booking.total_amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AppointmentsPage() {
  const bookings = useBookings();
  const now = Date.now();
  const upcoming = (bookings.data ?? []).filter(
    (booking) =>
      new Date(booking.starts_at).getTime() >= now &&
      !["CANCELLED", "COMPLETED", "EXPIRED"].includes(booking.status),
  );

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Appointments</p>
        <h1 className="mt-2 font-serif text-3xl">Upcoming appointments</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Confirmed slots that are still ahead of you.
        </p>
      </header>
      {bookings.isPending ? <LoadingState label="Loading appointments…" /> : null}
      {bookings.isError ? (
        <ErrorState
          message="Appointments could not be loaded."
          onRetry={() => bookings.refetch()}
        />
      ) : null}
      {bookings.data ? (
        <BookingTable rows={upcoming} empty="No upcoming appointments." />
      ) : null}
    </div>
  );
}

export function ConsultationsPage() {
  const bookings = useBookings();

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Consultations</p>
        <h1 className="mt-2 font-serif text-3xl">Your consultations</h1>
        <p className="mt-1 text-sm text-warm-grey">
          All consultation bookings, past and present.
        </p>
      </header>
      {bookings.isPending ? <LoadingState label="Loading consultations…" /> : null}
      {bookings.isError ? (
        <ErrorState
          message="Consultations could not be loaded."
          onRetry={() => bookings.refetch()}
        />
      ) : null}
      {bookings.data ? (
        <BookingTable rows={bookings.data} empty="You have no consultation bookings." />
      ) : null}
    </div>
  );
}
