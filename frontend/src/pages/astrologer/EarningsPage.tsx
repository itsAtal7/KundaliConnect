import { useQuery } from "@tanstack/react-query";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface PaymentRow {
  id: string;
  payment_number: string;
  purpose: string;
  amount: string;
  currency: string;
  status: string;
  verified_at: string | null;
  created_at: string;
}

export function EarningsPage() {
  const payments = useQuery({
    queryKey: ["astrologer-payments"],
    queryFn: async () => {
      const response = await api.get<Envelope<PaymentRow[]>>("/payments/", {
        params: { page_size: 50, purpose: "CONSULTATION" },
      });
      return response.data.data;
    },
  });

  const captured = (payments.data ?? [])
    .filter((payment) => payment.status === "PAID")
    .reduce((total, payment) => total + Number(payment.amount), 0);

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Earnings</p>
        <h1 className="mt-2 font-serif text-3xl">Consultation payments</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Captured consultation payments. Payouts are settled by the platform.
        </p>
      </header>

      <div className="surface-card p-5">
        <p className="text-xs uppercase tracking-wide text-warm-grey">Captured</p>
        <p className="mt-1 font-serif text-2xl text-maroon">{formatINR(String(captured))}</p>
      </div>

      {payments.isPending ? <LoadingState label="Loading payments…" /> : null}
      {payments.isError ? (
        <ErrorState
          message="Payments could not be loaded."
          onRetry={() => payments.refetch()}
        />
      ) : null}
      {payments.data && payments.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">
          No consultation payments yet.
        </div>
      ) : null}

      {payments.data && payments.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Payment</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Verified</th>
                <th className="px-4 py-3 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {payments.data.map((payment) => (
                <tr key={payment.id}>
                  <td className="px-4 py-3">{payment.payment_number}</td>
                  <td className="px-4 py-3 capitalize">
                    {payment.status.replace(/_/g, " ").toLowerCase()}
                  </td>
                  <td className="px-4 py-3 text-warm-grey">
                    {payment.verified_at
                      ? new Date(payment.verified_at).toLocaleDateString("en-IN", {
                          dateStyle: "medium",
                        })
                      : "—"}
                  </td>
                  <td className="px-4 py-3 text-right">{formatINR(payment.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
