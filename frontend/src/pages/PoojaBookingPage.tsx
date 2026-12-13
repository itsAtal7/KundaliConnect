import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import {
  api,
  apiErrorMessage,
  type Envelope,
  type PoojaBookingDetail,
  type PoojaServiceDetail,
} from "@/lib/api";
import { loadRazorpay, openCheckout, type RazorpayResponse } from "@/lib/razorpay";
import { useAuthStore } from "@/store/auth";

function istDate(offsetDays: number): string {
  const now = new Date();
  now.setDate(now.getDate() + offsetDays);
  return now.toISOString().slice(0, 10);
}

export function PoojaBookingPage() {
  const { slug = "" } = useParams();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);

  const service = useQuery({
    queryKey: ["pooja-service", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<PoojaServiceDetail>>(
        `/pooja-services/${slug}/`,
      );
      return response.data.data;
    },
    retry: false,
  });

  const [preferredDate, setPreferredDate] = useState(istDate(7));
  const [devoteeName, setDevoteeName] = useState(user?.full_name ?? "");
  const [gotra, setGotra] = useState("");
  const [includeBirth, setIncludeBirth] = useState(false);
  const [birthDate, setBirthDate] = useState("");
  const [birthTime, setBirthTime] = useState("");
  const [birthTimeUnknown, setBirthTimeUnknown] = useState(true);
  const [birthPlace, setBirthPlace] = useState("");
  const [contactName, setContactName] = useState(user?.full_name ?? "");
  const [contactEmail, setContactEmail] = useState(user?.email ?? "");
  const [whatsapp, setWhatsapp] = useState("");
  const [instructions, setInstructions] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const createBooking = useMutation({
    mutationFn: async () => {
      if (!acknowledged) {
        throw new Error("Please acknowledge the pooja policy and disclaimer.");
      }
      const payload: Record<string, unknown> = {
        service_id: service.data?.id,
        preferred_date: preferredDate,
        sankalp_details: { devotee_name: devoteeName, gotra },
        contact: { name: contactName, email: contactEmail, whatsapp },
        special_instructions: instructions,
        policy_acknowledged: true,
      };
      if (includeBirth) {
        payload.birth_details = {
          date_of_birth: birthDate,
          time_of_birth: birthTimeUnknown ? null : birthTime,
          birth_time_unknown: birthTimeUnknown,
          birth_place: birthPlace,
        };
      }
      const response = await api.post<Envelope<PoojaBookingDetail>>(
        "/pooja-bookings/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: async (booking) => {
      const payment = booking.payment;
      if (!payment) {
        navigate(`/pooja-bookings/${booking.id}/confirmation`, { replace: true });
        return;
      }
      if (!payment.configured || !payment.gateway_order_id || !payment.key_id) {
        navigate(`/pooja-bookings/${booking.id}/confirmation`, {
          replace: true,
          state: { paymentMessage: payment.message },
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
        description: booking.service_name_snapshot,
        order_id: payment.gateway_order_id,
        prefill: { name: contactName, email: contactEmail, contact: whatsapp },
        theme: { color: "#721F24" },
        handler: (response: RazorpayResponse) => {
          void (async () => {
            try {
              await api.post(`/payments/${payment.id}/verify/`, response);
              navigate(`/pooja-bookings/${booking.id}/confirmation`, { replace: true });
            } catch (err) {
              navigate(`/pooja-bookings/${booking.id}/confirmation`, {
                replace: true,
                state: { paymentMessage: apiErrorMessage(err) },
              });
            }
          })();
        },
        modal: {
          ondismiss: () => {
            setMessage(
              "Payment was not completed. Your booking is saved and still awaiting payment.",
            );
            navigate(`/pooja-bookings/${booking.id}/confirmation`, { replace: true });
          },
        },
      });
      if (!checkout) {
        setError("The payment window could not be opened. Please try again.");
      }
    },
    onError: (err) => setError(err instanceof Error ? err.message : apiErrorMessage(err)),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (includeBirth && (!birthDate || !birthPlace)) {
      setError("Add the birth date and place, or leave the birth details out.");
      return;
    }
    if (includeBirth && !birthTimeUnknown && !birthTime) {
      setError("Add the birth time or mark it as unknown.");
      return;
    }
    createBooking.mutate();
  }

  if (service.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading booking form…" />
      </div>
    );
  }
  if (service.isError || !service.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message="This pooja service could not be found." />
      </div>
    );
  }

  const item = service.data;

  return (
    <div className="container-page py-12">
      <nav className="text-sm text-warm-grey">
        <Link to="/pooja" className="hover:text-burgundy">
          Pooja & Anushthan
        </Link>
        <span aria-hidden> / </span>
        <Link to={`/pooja/${item.slug}`} className="hover:text-burgundy">
          {item.name}
        </Link>
        <span aria-hidden> / </span>
        <span className="text-brown">Book</span>
      </nav>

      <h1 className="mt-4 font-serif text-3xl">Book {item.name}</h1>
      <p className="mt-2 text-sm text-brown/80">
        Share the sankalp details and a preferred date. Our team confirms the muhurat and
        shares proof after the pooja.
      </p>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1.6fr_1fr]">
        <form onSubmit={submit} className="surface-card space-y-6 p-6">
          <div>
            <h2 className="font-serif text-xl">Sankalp details</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Devotee name</span>
                <input
                  required
                  value={devoteeName}
                  onChange={(event) => setDevoteeName(event.target.value)}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Gotra (optional)</span>
                <input
                  value={gotra}
                  onChange={(event) => setGotra(event.target.value)}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm sm:col-span-2">
                <span className="text-warm-grey">Preferred date</span>
                <input
                  required
                  type="date"
                  min={istDate(0)}
                  value={preferredDate}
                  onChange={(event) => setPreferredDate(event.target.value)}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
                <span className="text-xs text-warm-grey">
                  This is a request. The final muhurat date is confirmed by our team.
                </span>
              </label>
            </div>
          </div>

          <div className="border-t border-soft-beige/60 pt-6">
            <label className="flex items-center gap-3 text-sm text-brown/80">
              <input
                type="checkbox"
                checked={includeBirth}
                onChange={(event) => setIncludeBirth(event.target.checked)}
                className="h-4 w-4 rounded border-soft-beige accent-burgundy"
              />
              Add birth details (optional, traditionally used for the sankalp)
            </label>

            {includeBirth ? (
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Date of birth</span>
                  <input
                    type="date"
                    value={birthDate}
                    onChange={(event) => setBirthDate(event.target.value)}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Time of birth</span>
                  <input
                    type="time"
                    value={birthTime}
                    disabled={birthTimeUnknown}
                    onChange={(event) => setBirthTime(event.target.value)}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2 disabled:opacity-50"
                  />
                </label>
                <label className="flex items-center gap-2 text-sm text-brown/80">
                  <input
                    type="checkbox"
                    checked={birthTimeUnknown}
                    onChange={(event) => setBirthTimeUnknown(event.target.checked)}
                    className="h-4 w-4 rounded border-soft-beige accent-burgundy"
                  />
                  Birth time unknown
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Birthplace</span>
                  <input
                    value={birthPlace}
                    onChange={(event) => setBirthPlace(event.target.value)}
                    placeholder="City, state, country"
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
              </div>
            ) : null}
          </div>

          <div className="border-t border-soft-beige/60 pt-6">
            <h2 className="font-serif text-xl">Contact details</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-3">
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Name</span>
                <input
                  required
                  value={contactName}
                  onChange={(event) => setContactName(event.target.value)}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Email</span>
                <input
                  required
                  type="email"
                  value={contactEmail}
                  onChange={(event) => setContactEmail(event.target.value)}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">WhatsApp</span>
                <input
                  required
                  value={whatsapp}
                  onChange={(event) => setWhatsapp(event.target.value)}
                  placeholder="+91…"
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
            </div>
            <label className="mt-4 flex flex-col gap-1 text-sm">
              <span className="text-warm-grey">Notes for the team (optional)</span>
              <textarea
                rows={3}
                value={instructions}
                onChange={(event) => setInstructions(event.target.value)}
                className="rounded-md border border-soft-beige bg-white px-3 py-2"
              />
            </label>
          </div>

          <label className="flex items-start gap-3 text-sm text-brown/80">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(event) => setAcknowledged(event.target.checked)}
              className="mt-1 h-4 w-4 rounded border-soft-beige accent-burgundy"
            />
            <span>
              I understand that pooja and anushthan are traditional spiritual practices, not
              medical treatment, and that outcomes cannot be guaranteed.
            </span>
          </label>

          {error ? (
            <p role="alert" className="rounded-md border border-burgundy/30 bg-burgundy/5 px-3 py-2 text-sm text-burgundy">
              {error}
            </p>
          ) : null}
          {message ? <p className="text-sm text-brown/80">{message}</p> : null}

          <Button type="submit" className="w-full" disabled={createBooking.isPending}>
            {createBooking.isPending ? "Creating booking…" : "Continue to payment"}
          </Button>
          <p className="text-center text-xs text-warm-grey">
            Secure checkout by Razorpay — UPI, cards, net banking and wallets.
          </p>
        </form>

        <aside className="space-y-4">
          <div className="surface-card p-5 text-sm text-brown/80">
            <p className="font-serif text-lg text-maroon">Order summary</p>
            <div className="mt-4 flex justify-between gap-4">
              <span>Astrologer price</span>
              <span>{formatINR(item.effective_price)}</span>
            </div>
            <div className="mt-2 flex justify-between gap-4 text-warm-grey">
              <span>Platform fee</span>
              <span>added at checkout</span>
            </div>
            <p className="mt-4 text-xs text-warm-grey">
              The server confirms the final total before payment.
            </p>
          </div>
          <div className="rounded-lg border border-gold/40 bg-cream p-5 text-sm text-brown/80">
            <p className="font-serif text-lg text-maroon">What happens next</p>
            <ol className="mt-3 space-y-2">
              <li>We confirm the muhurat date with you.</li>
              <li>A practitioner is assigned and the pooja is performed.</li>
              <li>Photos and notes are published to your booking timeline.</li>
            </ol>
            <p className="mt-3 text-xs">{item.disclaimer}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
