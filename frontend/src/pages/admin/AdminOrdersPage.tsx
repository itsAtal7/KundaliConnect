import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope, type OrderDetail } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface OrderRow {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  grand_total: string;
  item_count: number;
  created_at: string;
}

const ORDER_STATUSES = [
  "PENDING",
  "CONFIRMED",
  "PROCESSING",
  "SHIPPED",
  "DELIVERED",
  "CANCELLED",
  "RETURNED",
  "REFUNDED",
];

const SHIPMENT_FIELDS = {
  carrier: "",
  awb: "",
  tracking_url: "",
  expected_delivery: "",
};

export function AdminOrdersPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [applied, setApplied] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [shipment, setShipment] = useState(SHIPMENT_FIELDS);
  const [refundReason, setRefundReason] = useState("");
  const [refundAmount, setRefundAmount] = useState("");

  const orders = useQuery({
    queryKey: ["admin-orders", applied],
    queryFn: async () => {
      const response = await api.get<Envelope<OrderRow[]>>("/admin/orders/", {
        params: { q: applied || undefined, page_size: 50 },
      });
      return response.data.data;
    },
  });

  const detail = useQuery({
    queryKey: ["admin-order", selected],
    enabled: Boolean(selected),
    queryFn: async () => {
      const response = await api.get<Envelope<OrderDetail>>(`/admin/orders/${selected}/`);
      return response.data.data;
    },
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["admin-orders"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-order"] });
  }

  const setStatus = useMutation({
    mutationFn: async () => {
      if (!selected || !nextStatus) return;
      await api.post(`/admin/orders/${selected}/status/`, {
        status: nextStatus,
        note,
      });
    },
    onSuccess: () => {
      setError(null);
      setNote("");
      setNextStatus("");
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const saveShipment = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      await api.post(`/admin/orders/${selected}/shipment/`, {
        carrier: shipment.carrier,
        awb: shipment.awb,
        tracking_url: shipment.tracking_url || "",
        expected_delivery: shipment.expected_delivery || null,
      });
    },
    onSuccess: () => {
      setError(null);
      setShipment(SHIPMENT_FIELDS);
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const createRefund = useMutation({
    mutationFn: async () => {
      if (!selected || !detail.data?.payment) return;
      await api.post("/admin/refunds/", {
        payment_id: detail.data.payment.id,
        reason: refundReason,
        ...(refundAmount ? { amount: refundAmount } : {}),
      });
    },
    onSuccess: () => {
      setError(null);
      setRefundReason("");
      setRefundAmount("");
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Orders</p>
        <h1 className="mt-2 font-serif text-3xl">Orders</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Every order across the shared marketplace. Open an order to update status, add
          tracking or record a refund.
        </p>
      </header>

      <form
        className="flex flex-wrap gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          setApplied(search.trim());
        }}
      >
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Order number, email or phone"
          className="min-w-[240px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
        />
        <Button type="submit" variant="ghost">
          Search
        </Button>
      </form>

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {orders.isPending ? <LoadingState label="Loading orders…" /> : null}
      {orders.isError ? (
        <ErrorState message="Orders could not be loaded." onRetry={() => orders.refetch()} />
      ) : null}
      {orders.data && orders.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">No orders found.</div>
      ) : null}

      {orders.data && orders.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[700px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Order</th>
                <th className="px-4 py-3">Placed</th>
                <th className="px-4 py-3">Items</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Payment</th>
                <th className="px-4 py-3 text-right">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {orders.data.map((order) => (
                <tr
                  key={order.id}
                  onClick={() => setSelected(order.order_number)}
                  className={`cursor-pointer hover:bg-cream/60 ${
                    selected === order.order_number ? "bg-cream/80" : ""
                  }`}
                >
                  <td className="px-4 py-3 font-medium">{order.order_number}</td>
                  <td className="px-4 py-3 text-warm-grey">
                    {new Date(order.created_at).toLocaleDateString("en-IN", {
                      dateStyle: "medium",
                    })}
                  </td>
                  <td className="px-4 py-3">{order.item_count}</td>
                  <td className="px-4 py-3 capitalize">
                    {order.status.replace(/_/g, " ").toLowerCase()}
                  </td>
                  <td className="px-4 py-3 capitalize">
                    {order.payment_status.replace(/_/g, " ").toLowerCase()}
                  </td>
                  <td className="px-4 py-3 text-right">{formatINR(order.grand_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {selected ? (
        <section className="surface-card space-y-5 p-5">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-serif text-2xl">Order {selected}</h2>
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="text-sm text-burgundy underline"
            >
              Close
            </button>
          </div>

          {detail.isPending ? <LoadingState label="Loading order…" /> : null}
          {detail.isError ? (
            <ErrorState message="Order could not be loaded." onRetry={() => detail.refetch()} />
          ) : null}

          {detail.data ? (
            <div className="grid gap-6 lg:grid-cols-2">
              <div>
                <h3 className="text-sm font-medium uppercase tracking-wide text-warm-grey">
                  Items
                </h3>
                <div className="mt-2 divide-y divide-soft-beige text-sm">
                  {detail.data.items.map((item) => (
                    <div key={item.id} className="flex items-center gap-3 py-2">
                      <span className="flex-1">{item.product_name_snapshot}</span>
                      <span className="text-warm-grey">× {item.quantity}</span>
                      <span>{formatINR(item.line_total)}</span>
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-sm">
                  <span className="text-warm-grey">Ship to: </span>
                  {detail.data.shipping_address_snapshot.line1},{" "}
                  {detail.data.shipping_address_snapshot.city}{" "}
                  {detail.data.shipping_address_snapshot.pincode}
                </p>
                <p className="mt-1 text-sm">
                  <span className="text-warm-grey">Contact: </span>
                  {detail.data.contact_email} · {detail.data.contact_phone}
                </p>
                {detail.data.shipment ? (
                  <p className="mt-2 text-sm">
                    <span className="text-warm-grey">Shipment: </span>
                    {detail.data.shipment.carrier} · {detail.data.shipment.awb} ·{" "}
                    {detail.data.shipment.status}
                  </p>
                ) : null}
                {detail.data.refunds.length > 0 ? (
                  <div className="mt-2 text-sm">
                    <span className="text-warm-grey">Refunds: </span>
                    {detail.data.refunds
                      .map((refund) => `${refund.refund_number} (${refund.status})`)
                      .join(", ")}
                  </div>
                ) : null}
              </div>

              <div className="space-y-5">
                <div>
                  <h3 className="text-sm font-medium uppercase tracking-wide text-warm-grey">
                    Change status
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <select
                      value={nextStatus}
                      onChange={(event) => setNextStatus(event.target.value)}
                      className="rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
                    >
                      <option value="">Choose status</option>
                      {ORDER_STATUSES.map((value) => (
                        <option key={value} value={value}>
                          {value.replace(/_/g, " ").toLowerCase()}
                        </option>
                      ))}
                    </select>
                    <input
                      value={note}
                      onChange={(event) => setNote(event.target.value)}
                      placeholder="Note (optional)"
                      className="min-w-[180px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
                    />
                    <Button
                      disabled={!nextStatus || setStatus.isPending}
                      onClick={() => setStatus.mutate()}
                    >
                      Update
                    </Button>
                  </div>
                </div>

                <div>
                  <h3 className="text-sm font-medium uppercase tracking-wide text-warm-grey">
                    Shipment
                  </h3>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {(
                      [
                        ["carrier", "Carrier"],
                        ["awb", "AWB number"],
                        ["tracking_url", "Tracking URL"],
                        ["expected_delivery", "Expected delivery"],
                      ] as const
                    ).map(([key, label]) => (
                      <label key={key} className="text-sm">
                        <span className="block text-warm-grey">{label}</span>
                        <input
                          type={key === "expected_delivery" ? "date" : "text"}
                          value={shipment[key]}
                          onChange={(event) =>
                            setShipment((current) => ({
                              ...current,
                              [key]: event.target.value,
                            }))
                          }
                          className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                        />
                      </label>
                    ))}
                  </div>
                  <Button
                    className="mt-2"
                    variant="ghost"
                    disabled={!shipment.carrier || !shipment.awb || saveShipment.isPending}
                    onClick={() => saveShipment.mutate()}
                  >
                    Save shipment
                  </Button>
                </div>

                {detail.data.payment ? (
                  <div>
                    <h3 className="text-sm font-medium uppercase tracking-wide text-warm-grey">
                      Refund
                    </h3>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <input
                        value={refundAmount}
                        onChange={(event) => setRefundAmount(event.target.value)}
                        placeholder="Amount (blank = full)"
                        className="w-40 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
                      />
                      <input
                        value={refundReason}
                        onChange={(event) => setRefundReason(event.target.value)}
                        placeholder="Reason"
                        className="min-w-[160px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
                      />
                      <Button
                        variant="ghost"
                        disabled={!refundReason || createRefund.isPending}
                        onClick={() => createRefund.mutate()}
                      >
                        Record refund
                      </Button>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
