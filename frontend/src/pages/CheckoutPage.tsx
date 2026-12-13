import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { api, apiErrorMessage, type Envelope, type OrderDetail } from "@/lib/api";
import { loadRazorpay, openCheckout, type RazorpayResponse } from "@/lib/razorpay";
import { useAuthStore } from "@/store/auth";
import { useCartStore } from "@/store/cart";

export function CheckoutPage() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const { cart, token, loading, fetchCart } = useCartStore();

  const [recipient, setRecipient] = useState(user?.full_name ?? "");
  const [phone, setPhone] = useState("");
  const [line1, setLine1] = useState("");
  const [line2, setLine2] = useState("");
  const [landmark, setLandmark] = useState("");
  const [city, setCity] = useState("");
  const [state, setState] = useState("");
  const [pincode, setPincode] = useState("");
  const [email, setEmail] = useState(user?.email ?? "");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    void fetchCart();
  }, [fetchCart]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await api.post<Envelope<OrderDetail>>(
        "/orders/checkout/",
        {
          shipping_address: {
            recipient_name: recipient,
            phone,
            line1,
            line2,
            landmark,
            city,
            state,
            pincode,
          },
          contact: { email, phone },
          customer_note: note,
          cart_token: token ?? undefined,
        },
        { headers: { "Idempotency-Key": crypto.randomUUID() } },
      );
      const order = response.data.data;
      const payment = order.payment;
      if (!payment || !payment.configured || !payment.gateway_order_id) {
        navigate(`/orders/${order.order_number}/confirmation`, {
          state: { order, paymentMessage: payment?.message },
        });
        return;
      }
      const loaded = await loadRazorpay();
      if (!loaded) {
        setError("The payment window could not be loaded. Please try again.");
        return;
      }
      const checkout = openCheckout({
        key: payment.key_id,
        amount: Math.round(Number(payment.amount) * 100),
        currency: payment.currency,
        name: "Kundali Connect",
        description: `Order ${order.order_number}`,
        order_id: payment.gateway_order_id,
        prefill: { name: recipient, email, contact: phone },
        theme: { color: "#721F24" },
        handler: (result: RazorpayResponse) => {
          void (async () => {
            try {
              await api.post(`/payments/${payment.id}/verify/`, result);
              navigate(`/orders/${order.order_number}/confirmation`, {
                state: { order },
              });
            } catch (err) {
              navigate(`/orders/${order.order_number}/confirmation`, {
                state: { order, paymentMessage: apiErrorMessage(err) },
              });
            }
          })();
        },
        modal: {
          ondismiss: () => {
            navigate(`/orders/${order.order_number}/confirmation`, {
              state: {
                order,
                paymentMessage: "Payment was not completed. Your order is saved as pending.",
              },
            });
          },
        },
      });
      if (!checkout) {
        setError("The payment window could not be opened. Please try again.");
      }
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading && !cart) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading checkout…" />
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="container-page py-16">
        <EmptyState title="Your cart is empty" hint="Add a product before checkout." />
        <div className="mt-4 text-center">
          <Link to="/shop" className="text-sm text-burgundy underline">
            Go to the shop
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container-page py-12">
      <h1 className="font-serif text-3xl">Checkout</h1>
      <p className="mt-2 text-sm text-brown/80">
        Shipping is India-only. The server confirms stock, prices and the final total.
      </p>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1.6fr_1fr]">
        <form onSubmit={submit} className="surface-card space-y-5 p-6">
          <h2 className="font-serif text-xl">Shipping address</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Recipient name</span>
              <input
                required
                value={recipient}
                onChange={(event) => setRecipient(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Phone</span>
              <input
                required
                value={phone}
                onChange={(event) => setPhone(event.target.value)}
                placeholder="+91…"
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Address line 1</span>
              <input
                required
                value={line1}
                onChange={(event) => setLine1(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Address line 2 (optional)</span>
              <input
                value={line2}
                onChange={(event) => setLine2(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Landmark (optional)</span>
              <input
                value={landmark}
                onChange={(event) => setLandmark(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">City</span>
              <input
                required
                value={city}
                onChange={(event) => setCity(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">State</span>
              <input
                required
                value={state}
                onChange={(event) => setState(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Pincode</span>
              <input
                required
                inputMode="numeric"
                pattern="[0-9]{6}"
                value={pincode}
                onChange={(event) => setPincode(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Email</span>
              <input
                required
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="text-warm-grey">Order note (optional)</span>
              <textarea
                rows={3}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
          </div>

          {error ? (
            <p role="alert" className="rounded-md border border-burgundy/30 bg-burgundy/5 px-3 py-2 text-sm text-burgundy">
              {error}
            </p>
          ) : null}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Placing order…" : "Place order and pay"}
          </Button>
          <p className="text-center text-xs text-warm-grey">
            Secure checkout by Razorpay — UPI, cards, net banking and wallets.
          </p>
        </form>

        <aside className="surface-card h-fit p-6">
          <h2 className="font-serif text-xl">Order summary</h2>
          <ul className="mt-4 space-y-3 text-sm">
            {cart.items.map((item) => (
              <li key={item.id} className="flex justify-between gap-3">
                <span className="text-brown/80">
                  {item.name} × {item.quantity}
                </span>
                <span>{formatINR(item.line_total)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 space-y-2 border-t border-soft-beige pt-3 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-warm-grey">Subtotal</dt>
              <dd>{formatINR(cart.subtotal)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-warm-grey">Platform fee</dt>
              <dd>{formatINR(cart.platform_fee_total)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-warm-grey">Shipping</dt>
              <dd>
                {cart.shipping_total === "0.00" ? "Free" : formatINR(cart.shipping_total)}
              </dd>
            </div>
            <div className="flex justify-between gap-2 border-t border-soft-beige pt-2 font-medium text-maroon">
              <dt>Total</dt>
              <dd>{formatINR(cart.grand_total)}</dd>
            </div>
          </dl>
          <p className="mt-3 text-xs text-warm-grey">
            The server recalculates this total from current prices before payment.
          </p>
        </aside>
      </div>
    </div>
  );
}
