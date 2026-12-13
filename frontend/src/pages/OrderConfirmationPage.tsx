import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import {
  api,
  apiErrorMessage,
  type Envelope,
  type OrderDetail,
  type OrderItem,
} from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useQuery } from "@tanstack/react-query";

const STATUS_LABELS: Record<string, string> = {
  PENDING_PAYMENT: "Pending payment",
  CONFIRMED: "Confirmed",
  PROCESSING: "Processing",
  PACKED: "Packed",
  SHIPPED: "Shipped",
  DELIVERED: "Delivered",
  CANCELLED: "Cancelled",
  RETURN_REQUESTED: "Return requested",
  RETURNED: "Returned",
  REFUNDED: "Refunded",
};

function ReviewForm({ item }: { item: OrderItem }) {
  const [rating, setRating] = useState("5");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [saving, setSaving] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (sent) {
    return (
      <p className="rounded-md border border-gold/50 bg-cream px-3 py-2 text-xs text-brown/80">
        Thank you. Your review is awaiting moderation.
      </p>
    );
  }

  return (
    <div className="rounded-md border border-soft-beige bg-cream/50 p-3">
      <p className="text-xs uppercase tracking-wide text-warm-grey">Review this item</p>
      <div className="mt-2 grid gap-2 sm:grid-cols-[90px_1fr]">
        <label className="flex flex-col gap-1 text-xs text-warm-grey">
          Rating
          <select
            value={rating}
            onChange={(event) => setRating(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-2 py-1.5 text-sm"
          >
            {[5, 4, 3, 2, 1].map((value) => (
              <option key={value} value={value}>
                {value} star{value === 1 ? "" : "s"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs text-warm-grey">
          Title (optional)
          <input
            value={title}
            maxLength={120}
            onChange={(event) => setTitle(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-2 py-1.5 text-sm"
          />
        </label>
      </div>
      <label className="mt-2 flex flex-col gap-1 text-xs text-warm-grey">
        Your review
        <textarea
          value={body}
          rows={3}
          maxLength={2000}
          onChange={(event) => setBody(event.target.value)}
          className="rounded-md border border-soft-beige bg-white px-2 py-1.5 text-sm"
        />
      </label>
      {error ? <p className="mt-2 text-xs text-burgundy">{error}</p> : null}
      <Button
        variant="ghost"
        className="mt-2"
        disabled={saving || body.trim().length < 5}
        onClick={() => {
          setSaving(true);
          setError(null);
          api
            .post(`/products/${item.product_slug_snapshot}/reviews/`, {
              order_item_id: item.id,
              rating: Number(rating),
              title,
              body,
            })
            .then(() => setSent(true))
            .catch((err) => setError(apiErrorMessage(err)))
            .finally(() => setSaving(false));
        }}
      >
        {saving ? "Sending…" : "Submit review"}
      </Button>
    </div>
  );
}

export function OrderConfirmationPage() {
  const { orderNumber = "" } = useParams();
  const { user } = useAuthStore();
  const location = useLocation();
  const state = location.state as
    | { order?: OrderDetail; paymentMessage?: string }
    | null;
  const [order, setOrder] = useState<OrderDetail | null>(state?.order ?? null);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [invoiceError, setInvoiceError] = useState<string | null>(null);

  const fetched = useQuery({
    queryKey: ["order", orderNumber],
    queryFn: async () => {
      const response = await api.get<Envelope<OrderDetail>>(`/orders/${orderNumber}/`);
      return response.data.data;
    },
    enabled: !order,
    retry: false,
  });

  const data = order ?? fetched.data;

  async function openInvoice() {
    if (!data) return;
    setInvoiceError(null);
    try {
      const response = await api.get(`/orders/${data.order_number}/invoice/`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data as Blob);
      window.open(url, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      setInvoiceError(apiErrorMessage(err));
    }
  }

  async function cancelOrder() {
    if (!data) return;
    setCancelling(true);
    setError(null);
    try {
      const response = await api.post<Envelope<OrderDetail>>(
        `/orders/${data.order_number}/cancel/`,
        { reason: "Cancelled by customer" },
      );
      setOrder(response.data.data);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCancelling(false);
    }
  }

  if (!data && fetched.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading your order…" />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="container-page py-16">
        <ErrorState message="This order could not be found." />
        <p className="mt-4 text-center text-sm text-warm-grey">
          Guest orders can be tracked with the order number and contact email.
        </p>
      </div>
    );
  }

  return (
    <div className="container-page max-w-3xl py-12">
      <p className="text-xs uppercase tracking-[0.2em] text-gold">Order</p>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="font-serif text-3xl">{data.order_number}</h1>
        <span className="rounded-full border border-gold/50 bg-cream px-3 py-1 text-xs uppercase tracking-wide text-brown">
          {STATUS_LABELS[data.status] ?? data.status}
        </span>
      </div>
      <p className="mt-2 text-sm text-brown/80">
        {data.item_count} item{data.item_count === 1 ? "" : "s"} ·{" "}
        {formatINR(data.grand_total)} · payment {data.payment_status.toLowerCase()}
      </p>

      {state?.paymentMessage ? (
        <p className="mt-4 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
          {state.paymentMessage}
        </p>
      ) : null}
      {error ? (
        <p className="mt-4 rounded-md border border-burgundy/30 bg-burgundy/5 px-4 py-3 text-sm text-burgundy">
          {error}
        </p>
      ) : null}

      <section className="surface-card mt-6 p-6">
        <h2 className="font-serif text-xl">Items</h2>
        <ul className="mt-4 space-y-4">
          {data.items.map((item) => (
            <li key={item.id} className="space-y-2">
              <div className="flex gap-4">
                <div className="h-16 w-16 shrink-0 overflow-hidden rounded-md border border-soft-beige bg-cream">
                  {item.image_url_snapshot ? (
                    <img
                      src={item.image_url_snapshot}
                      alt={item.product_name_snapshot}
                      className="h-full w-full object-cover"
                    />
                  ) : null}
                </div>
                <div className="flex-1 text-sm">
                  <p className="font-medium">{item.product_name_snapshot}</p>
                  <p className="text-warm-grey">
                    {item.quantity} × {formatINR(item.unit_price_snapshot)}
                  </p>
                </div>
                <span className="text-sm">{formatINR(item.line_total)}</span>
              </div>
              {item.can_review ? <ReviewForm item={item} /> : null}
              {!item.can_review && item.review_status ? (
                <p className="text-xs text-warm-grey">
                  Your review is {item.review_status.toLowerCase()}.
                </p>
              ) : null}
            </li>
          ))}
        </ul>

        <dl className="mt-5 space-y-2 border-t border-soft-beige pt-4 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Subtotal</dt>
            <dd>{formatINR(data.subtotal)}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Platform fee</dt>
            <dd>{formatINR(data.platform_fee_total)}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-warm-grey">Shipping</dt>
            <dd>
              {data.shipping_total === "0.00" ? "Free" : formatINR(data.shipping_total)}
            </dd>
          </div>
          <div className="flex justify-between gap-2 border-t border-soft-beige pt-2 font-medium text-maroon">
            <dt>Total</dt>
            <dd>{formatINR(data.grand_total)}</dd>
          </div>
        </dl>
      </section>

      <section className="surface-card mt-4 p-6 text-sm">
        <h2 className="font-serif text-xl">Shipping</h2>
        <p className="mt-3 text-brown/80">
          {data.shipping_address_snapshot.recipient_name}
          <br />
          {data.shipping_address_snapshot.line1}
          {data.shipping_address_snapshot.line2 ? (
            <>
              <br />
              {data.shipping_address_snapshot.line2}
            </>
          ) : null}
          <br />
          {data.shipping_address_snapshot.city}, {data.shipping_address_snapshot.state}{" "}
          {data.shipping_address_snapshot.pincode}
          <br />
          {data.contact_phone} · {data.contact_email}
        </p>
        {data.shipment ? (
          <p className="mt-3 text-brown/80">
            {data.shipment.carrier} · AWB {data.shipment.awb || "pending"}
            {data.shipment.tracking_url ? (
              <>
                {" "}
                ·{" "}
                <a
                  href={data.shipment.tracking_url}
                  className="text-burgundy underline"
                  target="_blank"
                  rel="noreferrer"
                >
                  Track shipment
                </a>
              </>
            ) : null}
          </p>
        ) : null}
      </section>

      <section className="surface-card mt-4 p-6">
        <h2 className="font-serif text-xl">Timeline</h2>
        <ol className="mt-4 space-y-3">
          {data.history.map((entry, index) => (
            <li key={`${entry.to_status}-${index}`} className="border-l-2 border-gold/50 pl-4">
              <p className="text-sm font-medium text-maroon">
                {STATUS_LABELS[entry.to_status] ?? entry.to_status}
              </p>
              {entry.note ? <p className="text-sm text-brown/80">{entry.note}</p> : null}
              <p className="text-xs text-warm-grey">
                {new Date(entry.created_at).toLocaleString("en-IN", {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </p>
            </li>
          ))}
        </ol>
      </section>

      {data.refunds.length > 0 ? (
        <section className="surface-card mt-4 p-6 text-sm">
          <h2 className="font-serif text-xl">Refunds</h2>
          <ul className="mt-3 space-y-2">
            {data.refunds.map((refund) => (
              <li key={refund.id} className="flex flex-wrap justify-between gap-2">
                <span className="text-brown/80">
                  {refund.refund_number} · {refund.status.toLowerCase()} · {refund.method.toLowerCase()}
                </span>
                <span>{formatINR(refund.amount)}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {data.invoice_available ? (
        <section className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-soft-beige bg-cream/60 p-5">
          <p className="text-sm text-brown/80">
            {user
              ? "An invoice PDF is available for this order."
              : "Sign in to download the invoice for this order."}
          </p>
          {user ? (
            <Button variant="ghost" onClick={() => void openInvoice()}>
              View invoice
            </Button>
          ) : (
            <Link to="/login" className="text-sm text-burgundy underline">
              Sign in
            </Link>
          )}
        </section>
      ) : null}
      {invoiceError ? (
        <p className="mt-2 text-xs text-burgundy">{invoiceError}</p>
      ) : null}

      {data.viewer_can_cancel ? (
        <section className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-soft-beige bg-cream/60 p-5">
          <p className="text-sm text-brown/80">
            Need to cancel? Orders can be cancelled before dispatch. A captured payment is
            refunded after review.
          </p>
          <Button variant="ghost" onClick={() => void cancelOrder()} disabled={cancelling}>
            {cancelling ? "Cancelling…" : "Cancel order"}
          </Button>
        </section>
      ) : null}

      <p className="mt-6 text-center text-sm text-warm-grey">
        <Link to="/shop" className="text-burgundy underline">
          Continue shopping
        </Link>
      </p>
    </div>
  );
}
