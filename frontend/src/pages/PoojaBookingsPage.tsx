import { useQuery } from "@tanstack/react-query";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";
import { useAuthStore } from "@/store/auth";

interface PoojaBookingRow {
  id: string;
  booking_number: string;
  status: string;
  service_name_snapshot: string;
  category_name_snapshot: string;
  preferred_date: string;
  confirmed_date: string | null;
  total_amount: string;
  payment_status: string | null;
  assigned_astrologer?: { display_name?: string } | null;
  created_at: string;
}

function label(value: string | null | undefined): string {
  if (!value) return "—";
  return value.replace(/_/g, " ").toLowerCase();
}

function day(value: string): string {
  return new Date(value).toLocaleDateString("en-IN", { dateStyle: "medium" });
}

export function PoojaBookingsPage() {
  const user = useAuthStore((state) => state.user);
  const isStaff = user?.role === "SUPER_ADMIN" || user?.role === "ASTROLOGER";

  const bookings = useQuery({
    queryKey: ["pooja-bookings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaBookingRow[]>>("/pooja-bookings/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Pooja bookings</p>
        <h1 className="mt-2 font-serif text-3xl">
          {isStaff ? "All pooja bookings" : "Your pooja bookings"}
        </h1>
        <p className="mt-1 text-sm text-warm-grey">
          {isStaff
            ? "Shared queue: every confirmed and pending pooja booking."
            : "Every pooja you booked, with its preferred date and status."}
        </p>
      </header>

      {bookings.isPending ? <LoadingState label="Loading pooja bookings…" /> : null}
      {bookings.isError ? (
        <ErrorState
          message="Pooja bookings could not be loaded."
          onRetry={() => bookings.refetch()}
        />
      ) : null}

      {bookings.data && bookings.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">
          No pooja bookings yet.
        </div>
      ) : null}

      {bookings.data && bookings.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Booking</th>
                <th className="px-4 py-3">Service</th>
                {isStaff ? <th className="px-4 py-3">Astrologer</th> : null}
                <th className="px-4 py-3">Preferred date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Payment</th>
                <th className="px-4 py-3 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {bookings.data.map((booking) => (
                <tr key={booking.id}>
                  <td className="px-4 py-3 font-medium">{booking.booking_number}</td>
                  <td className="px-4 py-3">
                    {booking.service_name_snapshot}
                    <span className="block text-xs text-warm-grey">
                      {booking.category_name_snapshot}
                    </span>
                  </td>
                  {isStaff ? (
                    <td className="px-4 py-3">
                      {booking.assigned_astrologer?.display_name ?? "—"}
                    </td>
                  ) : null}
                  <td className="px-4 py-3 text-warm-grey">
                    {booking.confirmed_date
                      ? `${day(booking.confirmed_date)} (confirmed)`
                      : day(booking.preferred_date)}
                  </td>
                  <td className="px-4 py-3 capitalize">{label(booking.status)}</td>
                  <td className="px-4 py-3 capitalize">{label(booking.payment_status)}</td>
                  <td className="px-4 py-3 text-right">
                    {formatINR(booking.total_amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
