import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  apiErrorMessage,
  type AstrologerDetail,
  type BookingDetail,
  type ConsultationService,
  type Envelope,
  type Slot,
} from "@/lib/api";
import { formatINR } from "@/lib/format";
import { loadRazorpay, openCheckout, type RazorpayResponse } from "@/lib/razorpay";
import { useAuthStore } from "@/store/auth";

const MODE_LABELS: Record<string, string> = {
  VIDEO: "Video call",
  PHONE: "Phone call",
  REPORT: "Written report",
};

const STEPS = ["Service", "Date & time", "Your details", "Review & pay"];

function isoDate(offsetDays: number): string {
  const date = new Date(Date.now() + offsetDays * 86_400_000);
  return date.toISOString().slice(0, 10);
}

export function BookingWizardPage() {
  const { slug = "" } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);

  const [step, setStep] = useState(0);
  const [serviceId, setServiceId] = useState(params.get("service") ?? "");
  const [date, setDate] = useState(isoDate(3));
  const [slotId, setSlotId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [created, setCreated] = useState<BookingDetail | null>(null);

  const [birth, setBirth] = useState({
    full_name: user?.full_name ?? "",
    date_of_birth: "",
    time_of_birth: "",
    birth_time_unknown: false,
    birth_place: "",
    current_location: "",
    gender: "",
  });
  const [questions, setQuestions] = useState("");
  const [contact, setContact] = useState({
    name: user?.full_name ?? "",
    email: user?.email ?? "",
    whatsapp: "",
  });

  const profile = useQuery({
    queryKey: ["astrologer", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<AstrologerDetail>>(`/astrologers/${slug}/`);
      return response.data.data;
    },
    retry: false,
  });

  const services = profile.data?.services ?? [];

  useEffect(() => {
    if (!serviceId && services.length > 0) {
      setServiceId(services[0].id);
    }
  }, [serviceId, services]);

  const selectedService: ConsultationService | null =
    services.find((service) => service.id === serviceId) ?? null;

  const slots = useQuery({
    queryKey: ["slots", slug, serviceId, date],
    enabled: Boolean(serviceId && date),
    queryFn: async () => {
      const response = await api.get<Envelope<{ slots: Slot[]; timezone: string }>>(
        `/astrologers/${slug}/slots/`,
        { params: { service: serviceId, date } },
      );
      return response.data.data;
    },
  });

  function validateStep(): boolean {
    setError(null);
    if (step === 0 && !selectedService) {
      setError("Choose a consultation service to continue.");
      return false;
    }
    if (step === 1 && !slotId) {
      setError("Choose an available time to continue.");
      return false;
    }
    if (step === 2) {
      if (!birth.full_name.trim() || !birth.date_of_birth || !birth.birth_place.trim()) {
        setError("Full name, date of birth and birthplace are required.");
        return false;
      }
      if (!birth.birth_time_unknown && !birth.time_of_birth) {
        setError("Add your birth time, or mark it as unknown.");
        return false;
      }
      if (!contact.name.trim() || !contact.email.trim() || !contact.whatsapp.trim()) {
        setError("Contact name, email and WhatsApp number are required.");
        return false;
      }
    }
    return true;
  }

  function goNext() {
    if (!validateStep()) return;
    setStep((value) => Math.min(STEPS.length - 1, value + 1));
  }

  function goBack() {
    setError(null);
    setStep((value) => Math.max(0, value - 1));
  }

  async function startPayment(booking: BookingDetail) {
    const payment = booking.payment;
    if (!payment) {
      navigate(`/bookings/${booking.id}/confirmation`, { replace: true });
      return;
    }

    if (!payment.configured || !payment.gateway_order_id || !payment.key_id) {
      navigate(`/bookings/${booking.id}/confirmation`, {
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

    const instance = openCheckout({
      key: payment.key_id,
      amount: Math.round(Number(payment.amount) * 100),
      currency: payment.currency,
      name: "Kundali Connect",
      description: booking.service_title_snapshot,
      order_id: payment.gateway_order_id,
      prefill: {
        name: contact.name,
        email: contact.email,
        contact: contact.whatsapp,
      },
      theme: { color: "#721F24" },
      handler: (response: RazorpayResponse) => {
        void (async () => {
          try {
            await api.post(`/payments/${payment.id}/verify/`, response);
            navigate(`/bookings/${booking.id}/confirmation`, { replace: true });
          } catch (err) {
            setError(apiErrorMessage(err));
            navigate(`/bookings/${booking.id}/confirmation`, {
              replace: true,
              state: { paymentMessage: apiErrorMessage(err) },
            });
          }
        })();
      },
      modal: {
        ondismiss: () => {
          navigate(`/bookings/${booking.id}/confirmation`, {
            replace: true,
            state: {
              paymentMessage:
                "Payment was not completed. Your slot is held for a short window — see your booking for details.",
            },
          });
        },
      },
    });

    if (!instance) {
      setError("The payment window could not be opened. Please try again.");
    }
  }

  async function submitBooking(event: FormEvent) {
    event.preventDefault();
    if (!selectedService || !slotId) {
      setError("Your booking details are incomplete.");
      return;
    }
    if (!acknowledged) {
      setError("Please acknowledge the consultation policy and disclaimer.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const response = await api.post<Envelope<BookingDetail>>("/bookings/", {
        service_id: selectedService.id,
        slot_id: slotId,
        birth_details: {
          full_name: birth.full_name,
          date_of_birth: birth.date_of_birth,
          time_of_birth: birth.birth_time_unknown ? null : birth.time_of_birth,
          birth_time_unknown: birth.birth_time_unknown,
          birth_place: birth.birth_place,
          current_location: birth.current_location || undefined,
          gender: birth.gender || undefined,
        },
        questions,
        contact,
        policy_acknowledged: true,
      });
      const booking = response.data.data;
      setCreated(booking);
      await startPayment(booking);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (profile.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Preparing your booking…" />
      </div>
    );
  }

  if (profile.isError || !profile.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message="This astrologer could not be loaded." />
      </div>
    );
  }

  const astrologer = profile.data;
  const slotList = slots.data?.slots ?? [];

  return (
    <div className="container-page py-10">
      <nav className="text-sm text-warm-grey">
        <Link to={`/astrologers/${astrologer.slug}`} className="hover:text-burgundy">
          {astrologer.display_name}
        </Link>
        <span aria-hidden> / </span>
        <span className="text-brown">Book a consultation</span>
      </nav>

      <header className="mt-4 max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Booking</p>
        <h1 className="mt-2 font-serif text-3xl sm:text-4xl">
          Book with {astrologer.display_name}
        </h1>
        <p className="mt-2 text-sm text-brown/80">
          Times are shown in IST. Your slot is held for 15 minutes while you pay.
        </p>
      </header>

      <ol className="mt-8 grid gap-2 sm:grid-cols-4" aria-label="Booking steps">
        {STEPS.map((label, index) => (
          <li
            key={label}
            className={`rounded-md border px-3 py-2 text-xs ${
              index === step
                ? "border-gold bg-cream font-semibold text-maroon"
                : index < step
                  ? "border-soft-beige bg-white text-brown/70"
                  : "border-soft-beige/60 text-warm-grey"
            }`}
          >
            <span className="mr-2">0{index + 1}</span>
            {label}
          </li>
        ))}
      </ol>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_1fr]">
        <section className="surface-card p-6">
          {step === 0 ? (
            <div>
              <h2 className="font-serif text-2xl">Choose a consultation</h2>
              <div className="mt-4 space-y-3">
                {services.map((service) => (
                  <label
                    key={service.id}
                    className={`flex cursor-pointer flex-col gap-1 rounded-md border p-4 transition-colors ${
                      serviceId === service.id
                        ? "border-gold bg-cream"
                        : "border-soft-beige hover:border-gold/60"
                    }`}
                  >
                    <span className="flex items-center justify-between gap-3">
                      <span className="font-medium text-maroon">{service.title}</span>
                      <input
                        type="radio"
                        name="service"
                        value={service.id}
                        checked={serviceId === service.id}
                        onChange={() => {
                          setServiceId(service.id);
                          setSlotId("");
                        }}
                        className="h-4 w-4 accent-burgundy"
                      />
                    </span>
                    <span className="text-xs text-warm-grey">
                      {service.category.name} · {MODE_LABELS[service.mode] ?? service.mode} ·{" "}
                      {service.duration_minutes} min
                    </span>
                    <span className="text-sm text-brown/80">
                      {formatINR(service.price)} astrologer fee
                    </span>
                  </label>
                ))}
                {services.length === 0 ? (
                  <p className="text-sm text-warm-grey">
                    This astrologer has no open services right now.
                  </p>
                ) : null}
              </div>
            </div>
          ) : null}

          {step === 1 ? (
            <div>
              <h2 className="font-serif text-2xl">Pick a date and time</h2>
              <p className="mt-2 text-sm text-warm-grey">
                Availability follows the astrologer's weekly schedule and blocked dates.
              </p>
              <label className="mt-4 flex max-w-xs flex-col gap-1 text-sm">
                <span className="text-warm-grey">Date</span>
                <input
                  type="date"
                  value={date}
                  min={isoDate(1)}
                  max={isoDate(60)}
                  onChange={(event) => {
                    setDate(event.target.value);
                    setSlotId("");
                  }}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>

              {slots.isPending ? <LoadingState label="Checking availability…" /> : null}
              {slots.isError ? (
                <ErrorState
                  message="Availability could not be loaded."
                  onRetry={() => slots.refetch()}
                />
              ) : null}
              {slots.data && slotList.length === 0 ? (
                <p className="mt-6 rounded-md border border-soft-beige bg-cream/40 px-4 py-3 text-sm text-brown/80">
                  No slots are open on this date. Try another day.
                </p>
              ) : null}

              {slotList.length > 0 ? (
                <div className="mt-5 grid grid-cols-3 gap-2 sm:grid-cols-4">
                  {slotList.map((slot) => (
                    <button
                      key={slot.id}
                      type="button"
                      onClick={() => setSlotId(slot.id)}
                      className={`rounded-md border px-2 py-2 text-sm ${
                        slotId === slot.id
                          ? "border-gold bg-burgundy text-ivory"
                          : "border-soft-beige bg-white text-brown hover:border-gold"
                      }`}
                      aria-pressed={slotId === slot.id}
                    >
                      {slot.label}
                    </button>
                  ))}
                </div>
              ) : null}
              <p className="mt-3 text-xs text-warm-grey">All times are IST.</p>
            </div>
          ) : null}

          {step === 2 ? (
            <div>
              <h2 className="font-serif text-2xl">Your birth details</h2>
              <p className="mt-2 text-sm text-warm-grey">
                These details are encrypted and shown only to your astrologer.
              </p>

              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Full name</span>
                  <input
                    required
                    value={birth.full_name}
                    onChange={(event) => setBirth({ ...birth, full_name: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Date of birth</span>
                  <input
                    required
                    type="date"
                    value={birth.date_of_birth}
                    onChange={(event) => setBirth({ ...birth, date_of_birth: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Time of birth</span>
                  <input
                    type="time"
                    value={birth.time_of_birth}
                    disabled={birth.birth_time_unknown}
                    onChange={(event) => setBirth({ ...birth, time_of_birth: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2 disabled:opacity-50"
                  />
                </label>
                <label className="flex items-center gap-2 self-end pb-2 text-sm">
                  <input
                    type="checkbox"
                    checked={birth.birth_time_unknown}
                    onChange={(event) =>
                      setBirth({ ...birth, birth_time_unknown: event.target.checked })
                    }
                    className="h-4 w-4 rounded border-soft-beige accent-burgundy"
                  />
                  Birth time unknown
                </label>
                <label className="flex flex-col gap-1 text-sm sm:col-span-2">
                  <span className="text-warm-grey">Birthplace</span>
                  <input
                    required
                    value={birth.birth_place}
                    onChange={(event) => setBirth({ ...birth, birth_place: event.target.value })}
                    placeholder="City, state, country"
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Current location (optional)</span>
                  <input
                    value={birth.current_location}
                    onChange={(event) =>
                      setBirth({ ...birth, current_location: event.target.value })
                    }
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Gender (optional)</span>
                  <select
                    value={birth.gender}
                    onChange={(event) => setBirth({ ...birth, gender: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  >
                    <option value="">Prefer not to say</option>
                    <option value="FEMALE">Female</option>
                    <option value="MALE">Male</option>
                    <option value="OTHER">Other</option>
                  </select>
                </label>
              </div>

              <label className="mt-4 flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Your questions</span>
                <textarea
                  rows={4}
                  value={questions}
                  onChange={(event) => setQuestions(event.target.value)}
                  placeholder="What would you like the astrologer to focus on?"
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>

              <h3 className="mt-6 font-serif text-xl">Contact details</h3>
              <div className="mt-4 grid gap-4 sm:grid-cols-3">
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Name</span>
                  <input
                    required
                    value={contact.name}
                    onChange={(event) => setContact({ ...contact, name: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">Email</span>
                  <input
                    required
                    type="email"
                    value={contact.email}
                    onChange={(event) => setContact({ ...contact, email: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">WhatsApp</span>
                  <input
                    required
                    value={contact.whatsapp}
                    onChange={(event) => setContact({ ...contact, whatsapp: event.target.value })}
                    placeholder="+91…"
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
              </div>
            </div>
          ) : null}

          {step === 3 ? (
            <form onSubmit={submitBooking}>
              <h2 className="font-serif text-2xl">Review and pay</h2>
              <dl className="mt-5 space-y-3 text-sm">
                <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
                  <dt className="text-warm-grey">Astrologer</dt>
                  <dd>{astrologer.display_name}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
                  <dt className="text-warm-grey">Consultation</dt>
                  <dd>{selectedService?.title}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
                  <dt className="text-warm-grey">Time (IST)</dt>
                  <dd>{date} · {slotList.find((slot) => slot.id === slotId)?.label}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
                  <dt className="text-warm-grey">Astrologer fee</dt>
                  <dd>{selectedService ? formatINR(selectedService.price) : "—"}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-soft-beige/60 pb-2">
                  <dt className="text-warm-grey">Platform fee</dt>
                  <dd className="text-right text-xs text-warm-grey">
                    Added on top (default 10%) and confirmed by the server
                  </dd>
                </div>
                <div className="flex justify-between gap-4 pt-1">
                  <dt className="text-warm-grey">Birth details</dt>
                  <dd>{birth.full_name}, {birth.date_of_birth}</dd>
                </div>
              </dl>

              <label className="mt-6 flex items-start gap-3 text-sm text-brown/80">
                <input
                  type="checkbox"
                  checked={acknowledged}
                  onChange={(event) => setAcknowledged(event.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-soft-beige accent-burgundy"
                />
                <span>
                  I acknowledge the{" "}
                  <Link to="/legal/consultation-policy" className="text-burgundy underline">
                    consultation policy
                  </Link>{" "}
                  and{" "}
                  <Link to="/legal/disclaimer" className="text-burgundy underline">
                    disclaimer
                  </Link>
                  . I understand outcomes cannot be guaranteed.
                </span>
              </label>

              <Button type="submit" className="mt-6 w-full" disabled={submitting}>
                {submitting ? "Creating booking…" : "Continue to payment"}
              </Button>
              <p className="mt-3 text-center text-xs text-warm-grey">
                Secure checkout by Razorpay — UPI, cards, net banking and wallets.
              </p>
            </form>
          ) : null}

          {error ? (
            <p role="alert" className="mt-4 rounded-md border border-burgundy/30 bg-burgundy/5 px-3 py-2 text-sm text-burgundy">
              {error}
            </p>
          ) : null}

          {created ? (
            <p className="mt-4 text-sm text-brown/80">
              Booking {created.booking_number} is held. Complete payment to confirm it.
            </p>
          ) : null}

          <div className="mt-6 flex items-center justify-between gap-3">
            <Button type="button" variant="ghost" onClick={goBack} disabled={step === 0}>
              Back
            </Button>
            {step < STEPS.length - 1 ? (
              <Button type="button" onClick={goNext}>
                Continue
              </Button>
            ) : null}
          </div>
        </section>

        <aside className="space-y-4">
          <div className="rounded-lg border border-gold/40 bg-cream p-5">
            <p className="font-serif text-lg text-maroon">How booking works</p>
            <ol className="mt-3 space-y-2 text-sm text-brown/80">
              <li>Your slot is held for 15 minutes while you pay.</li>
              <li>Payment is verified on our server before confirmation.</li>
              <li>Your astrologer receives the booking and birth details.</li>
              <li>Cancel free of charge up to 24 hours before the start.</li>
            </ol>
          </div>
          <div className="surface-card p-5 text-sm text-brown/80">
            <p className="font-serif text-lg text-maroon">Privacy</p>
            <p className="mt-2">
              Birth details and questions are encrypted at rest. They are visible only to you
              and the astrologer assigned to this booking.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
