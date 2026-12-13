import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, type Envelope } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface OrderRow {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  grand_total: string;
  currency: string;
  item_count: number;
  created_at: string;
}

function label(value: string): string {
  return value.replace(/_/g, " ").toLowerCase();
}

export function OrdersPage() {
  const orders = useQuery({
    queryKey: ["customer-orders"],
    queryFn: async () => {
      const response = await api.get<Envelope<OrderRow[]>>("/orders/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Orders</p>
        <h1 className="mt-2 font-serif text-3xl">Your orders</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Every order, its payment state and delivery status.
        </p>
      </header>

      {orders.isPending ? <LoadingState label="Loading your orders…" /> : null}
      {orders.isError ? (
        <ErrorState message="Orders could not be loaded." onRetry={() => orders.refetch()} />
      ) : null}
      {orders.data && orders.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">
          You have no orders yet.{" "}
          <Link to="/shop" className="text-burgundy underline">
            Visit the shop
          </Link>
          .
        </div>
      ) : null}

      {orders.data && orders.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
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
                <tr key={order.id}>
                  <td className="px-4 py-3">
                    <Link
                      to={`/orders/${order.order_number}/confirmation`}
                      className="text-burgundy underline"
                    >
                      {order.order_number}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-warm-grey">
                    {new Date(order.created_at).toLocaleDateString("en-IN", {
                      dateStyle: "medium",
                    })}
                  </td>
                  <td className="px-4 py-3">{order.item_count}</td>
                  <td className="px-4 py-3 capitalize">{label(order.status)}</td>
                  <td className="px-4 py-3 capitalize">{label(order.payment_status)}</td>
                  <td className="px-4 py-3 text-right">{formatINR(order.grand_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
