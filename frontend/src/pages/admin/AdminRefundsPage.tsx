import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface RefundRow {
  id: string;
  refund_number: string;
  payment_number: string;
  amount: string;
  currency: string;
  reason: string;
  status: string;
  method: string;
  processed_at: string | null;
  created_at: string;
}

const STATUSES = ["", "PENDING", "PROCESSED", "FAILED"];

export function AdminRefundsPage() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState("");
  const [paymentId, setPaymentId] = useState("");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const refunds = useQuery({
    queryKey: ["admin-refunds", status],
    queryFn: async () => {
      const response = await api.get<Envelope<RefundRow[]>>("/admin/refunds/", {
        params: { status: status || undefined, page_size: 50 },
      });
      return response.data.data;
    },
  });

  const create = useMutation({
    mutationFn: async () => {
      await api.post("/admin/refunds/", {
        payment_id: paymentId.trim(),
        reason,
        ...(amount ? { amount } : {}),
      });
    },
    onSuccess: async () => {
      setError(null);
      setPaymentId("");
      setAmount("");
      setReason("");
      await queryClient.invalidateQueries({ queryKey: ["admin-refunds"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Payments</p>
        <h1 className="mt-2 font-serif text-3xl">Refunds</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Refund ledger. Record a refund from an order, or enter a payment ID below.
        </p>
      </header>

      <section className="surface-card p-5">
        <h2 className="font-serif text-xl">Record a refund</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            value={paymentId}
            onChange={(event) => setPaymentId(event.target.value)}
            placeholder="Payment ID"
            className="min-w-[260px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
          />
          <input
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            placeholder="Amount (blank = full)"
            className="w-44 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
          />
          <input
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="Reason"
            className="min-w-[180px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
          />
          <Button
            disabled={!paymentId.trim() || !reason || create.isPending}
            onClick={() => create.mutate()}
          >
            Record
          </Button>
        </div>
        {error ? (
          <p role="alert" className="mt-2 text-sm text-red-800">
            {error}
          </p>
        ) : null}
      </section>

      <div className="flex flex-wrap items-center gap-2">
        {STATUSES.map((value) => (
          <button
            key={value || "ALL"}
            type="button"
            onClick={() => setStatus(value)}
            className={`rounded-full border px-3 py-1 text-sm ${
              status === value
                ? "border-burgundy bg-burgundy text-white"
                : "border-soft-beige bg-white text-brown"
            }`}
          >
            {value ? value.toLowerCase() : "all"}
          </button>
        ))}
      </div>

      {refunds.isPending ? <LoadingState label="Loading refunds…" /> : null}
      {refunds.isError ? (
        <ErrorState message="Refunds could not be loaded." onRetry={() => refunds.refetch()} />
      ) : null}
      {refunds.data && refunds.data.length === 0 ? (
        <EmptyState title="No refunds" hint="Recorded refunds appear here." />
      ) : null}

      {refunds.data && refunds.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Refund</th>
                <th className="px-4 py-3">Payment</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {refunds.data.map((refund) => (
                <tr key={refund.id}>
                  <td className="px-4 py-3 font-medium">{refund.refund_number}</td>
                  <td className="px-4 py-3 text-warm-grey">{refund.payment_number}</td>
                  <td className="px-4 py-3">{formatINR(refund.amount)}</td>
                  <td className="px-4 py-3 text-warm-grey">{refund.reason}</td>
                  <td className="px-4 py-3 capitalize">{refund.status.toLowerCase()}</td>
                  <td className="px-4 py-3 text-warm-grey">
                    {new Date(refund.created_at).toLocaleDateString("en-IN")}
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
