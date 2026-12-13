import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { formatINR } from "@/lib/format";
import { api, type DashboardData, type Envelope } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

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
  SCHEDULED: "Scheduled",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  PAID: "Paid",
  PENDING: "Pending",
  FAILED: "Failed",
  UNPAID: "Unpaid",
};

function label(value: string | null | undefined): string {
  if (!value) return "—";
  return STATUS_LABELS[value] ?? value.replace(/_/g, " ").toLowerCase();
}

function when(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function Kpi({
  title,
  value,
  hint,
  to,
}: {
  title: string;
  value: string;
  hint?: string;
  to?: string;
}) {
  const body = (
    <>
      <p className="text-xs uppercase tracking-wide text-warm-grey">{title}</p>
      <p className="mt-1 font-serif text-2xl text-maroon">{value}</p>
      {hint ? <p className="mt-1 text-xs text-warm-grey">{hint}</p> : null}
    </>
  );
  if (!to) {
    return <div className="surface-card p-4">{body}</div>;
  }
  return (
    <Link
      to={to}
      className="surface-card block p-4 transition hover:border-gold/60 hover:shadow-sm"
    >
      {body}
    </Link>
  );
}

export function DashboardPage() {
  const { user } = useAuthStore();
  const role = user?.role ?? "CUSTOMER";
  const path =
    role === "SUPER_ADMIN"
      ? "/dashboard/admin/"
      : role === "ASTROLOGER"
        ? "/dashboard/astrologer/"
        : "/dashboard/customer/";
  const base = role === "SUPER_ADMIN" ? "/admin" : role === "ASTROLOGER" ? "/astrologer" : "";
  const ordersPath = role === "CUSTOMER" ? "/orders" : `${base}/orders`;
  const consultationsPath =
    role === "CUSTOMER"
      ? "/consultations"
      : role === "ASTROLOGER"
        ? "/astrologer/appointments"
        : "/admin/consultations";
  const poojaPath =
    role === "CUSTOMER" ? "/pooja-bookings" : `${base}/pooja-bookings`;
  const reviewsPath = role === "CUSTOMER" ? "" : `${base}/reviews`;

  const dashboard = useQuery({
    queryKey: ["dashboard", role],
    queryFn: async () => {
      const response = await api.get<Envelope<DashboardData>>(path);
      return response.data.data;
    },
    enabled: Boolean(user),
  });

  if (!user) {
    return (
      <div className="container-page py-16 text-center">
        <p className="text-sm text-brown/80">Sign in to open your dashboard.</p>
        <ButtonLink to="/login" className="mt-4">
          Sign in
        </ButtonLink>
      </div>
    );
  }
  if (dashboard.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label="Loading your dashboard…" />
      </div>
    );
  }
  if (dashboard.isError || !dashboard.data) {
    return (
      <div className="container-page py-16">
        <ErrorState
          message="Your dashboard could not be loaded."
          onRetry={() => dashboard.refetch()}
        />
      </div>
    );
  }

  const data = dashboard.data;
  const orders = data.orders;
  const consultations = data.consultations;
  const pooja = data.pooja;

  return (
    <div className="container-page py-10">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Dashboard</p>
          <h1 className="mt-2 font-serif text-3xl">
            {data.profile?.display_name ?? data.profile?.full_name ?? user.full_name}
          </h1>
          <p className="mt-1 text-sm text-warm-grey">
            {role === "SUPER_ADMIN"
              ? "Platform overview"
              : role === "ASTROLOGER"
                ? "Your practice and the shared marketplace"
                : "Your orders, bookings, messages and notifications"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to="/messages" variant="ghost">
            Messages
          </ButtonLink>
          <ButtonLink to={`${base}/notifications`} variant="ghost">
            Notifications
          </ButtonLink>
          {role === "SUPER_ADMIN" ? (
            <>
              <ButtonLink to="/admin/products" variant="ghost">
                Products
              </ButtonLink>
              <ButtonLink to="/admin/consultations" variant="ghost">
                Consultation requests
              </ButtonLink>
            </>
          ) : role === "ASTROLOGER" ? (
            <>
              <ButtonLink to="/astrologer/products" variant="ghost">
                Products
              </ButtonLink>
              <ButtonLink to="/astrologer/consultation" variant="ghost">
                Consultations
              </ButtonLink>
            </>
          ) : null}
        </div>
      </header>

      <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi
          title="Orders"
          value={String(orders?.total ?? 0)}
          to={ordersPath}
          hint={
            role === "CUSTOMER"
              ? `${orders?.active ?? 0} in progress · ${orders?.delivered ?? 0} delivered`
              : `${orders?.open ?? 0} open`
          }
        />
        <Kpi
          title="Consultations"
          value={String(consultations?.total ?? 0)}
          to={consultationsPath}
          hint={`${consultations?.upcoming ?? 0} upcoming`}
        />
        <Kpi
          title="Pooja bookings"
          value={String(pooja?.total ?? 0)}
          to={poojaPath}
          hint={`${pooja?.upcoming ?? 0} upcoming`}
        />
        {role === "CUSTOMER" ? (
          <Kpi
            title="Payments"
            value={formatINR(data.payments?.captured ?? "0")}
            hint={`${formatINR(data.payments?.refunded ?? "0")} refunded`}
          />
        ) : (
          <Kpi
            title="Captured payments"
            value={formatINR(data.payments?.captured ?? "0")}
            hint={`${formatINR(data.payments?.refunded ?? "0")} refunded`}
          />
        )}
      </section>

      <section className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {role === "CUSTOMER" ? (
          <>
            <Kpi
              title="Unread messages"
              value={String(data.messages?.unread ?? 0)}
              to="/messages"
              hint={`${data.messages?.conversations ?? 0} conversations`}
            />
            <Kpi title="Unread notifications" value={String(data.notifications?.unread ?? 0)} />
            <Kpi title="Saved addresses" value={String(data.addresses?.count ?? 0)} />
          </>
        ) : (
          <>
            <Kpi
              title="Products"
              value={String(data.catalogue?.products ?? 0)}
              to={`${base}/products`}
              hint={`${data.catalogue?.low_stock ?? 0} low stock`}
            />
            <Kpi
              title="Pending reviews"
              value={String(data.reviews?.pending ?? 0)}
              to={reviewsPath}
            />
            <Kpi
              title="Unread messages"
              value={String(data.messages?.unread ?? 0)}
              to="/messages"
              hint={`${data.messages?.conversations ?? 0} conversations`}
            />
            {role === "SUPER_ADMIN" ? (
              <Kpi
                title="Astrologers"
                value={String(data.catalogue?.astrologers ?? 0)}
                hint={`${data.catalogue?.pending_astrologers ?? 0} pending verification`}
              />
            ) : null}
          </>
        )}
      </section>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <section className="surface-card p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl">Recent orders</h2>
            <span className="text-xs text-warm-grey">shared visibility</span>
          </div>
          {(data.recent_orders ?? []).length === 0 ? (
            <p className="mt-3 text-sm text-warm-grey">No orders yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-soft-beige text-sm">
              {(data.recent_orders ?? []).map((order) => (
                <li key={order.id} className="flex flex-wrap justify-between gap-2 py-2">
                  <Link
                    to={`/orders/${order.order_number}/confirmation`}
                    className="text-burgundy underline"
                  >
                    {order.order_number}
                  </Link>
                  <span className="text-warm-grey">{label(order.status)}</span>
                  <span>{formatINR(order.grand_total)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="surface-card p-5">
          <h2 className="font-serif text-xl">Recent consultations</h2>
          {(data.recent_consultations ?? []).length === 0 ? (
            <p className="mt-3 text-sm text-warm-grey">No consultations yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-soft-beige text-sm">
              {(data.recent_consultations ?? []).map((booking) => (
                <li key={booking.id} className="py-2">
                  <div className="flex flex-wrap justify-between gap-2">
                    <span className="font-medium">{booking.service}</span>
                    <span className="text-warm-grey">{label(booking.status)}</span>
                  </div>
                  <p className="text-xs text-warm-grey">
                    {booking.booking_number} · {booking.astrologer} · {when(booking.starts_at)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="surface-card p-5">
          <h2 className="font-serif text-xl">Recent pooja bookings</h2>
          {(data.recent_pooja ?? []).length === 0 ? (
            <p className="mt-3 text-sm text-warm-grey">No pooja bookings yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-soft-beige text-sm">
              {(data.recent_pooja ?? []).map((booking) => (
                <li key={booking.id} className="py-2">
                  <div className="flex flex-wrap justify-between gap-2">
                    <span className="font-medium">{booking.service}</span>
                    <span className="text-warm-grey">{label(booking.status)}</span>
                  </div>
                  <p className="text-xs text-warm-grey">
                    {booking.booking_number} · preferred {booking.preferred_date}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        {role === "CUSTOMER" ? (
          <section className="surface-card p-5">
            <h2 className="font-serif text-xl">Recent notifications</h2>
            {(data.recent_notifications ?? []).length === 0 ? (
              <p className="mt-3 text-sm text-warm-grey">Nothing yet.</p>
            ) : (
              <ul className="mt-3 divide-y divide-soft-beige text-sm">
                {(data.recent_notifications ?? []).map((item) => (
                  <li key={item.id} className="py-2">
                    <p className={item.is_read ? "text-brown/70" : "font-medium"}>
                      {item.title}
                    </p>
                    <p className="text-xs text-warm-grey">{when(item.created_at)}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ) : (
          <section className="surface-card p-5">
            <h2 className="font-serif text-xl">
              {role === "SUPER_ADMIN" ? "Recent audit entries" : "Recent messages"}
            </h2>
            {role === "SUPER_ADMIN" ? (
              (data.recent_audit ?? []).length === 0 ? (
                <p className="mt-3 text-sm text-warm-grey">No audit entries yet.</p>
              ) : (
                <ul className="mt-3 divide-y divide-soft-beige text-sm">
                  {(data.recent_audit ?? []).map((entry) => (
                    <li key={entry.id} className="flex flex-wrap justify-between gap-2 py-2">
                      <span>{entry.action.replace(/\./g, " · ")}</span>
                      <span className="text-xs text-warm-grey">
                        {entry.actor ?? "system"} · {when(entry.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              )
            ) : (data.recent_conversations ?? []).length === 0 ? (
              <p className="mt-3 text-sm text-warm-grey">No conversations yet.</p>
            ) : (
              <ul className="mt-3 divide-y divide-soft-beige text-sm">
                {(data.recent_conversations ?? []).map((conversation) => (
                  <li key={conversation.id} className="flex flex-wrap justify-between gap-2 py-2">
                    <Link to={`/messages/${conversation.id}`} className="text-burgundy underline">
                      {conversation.customer}
                    </Link>
                    <span className="text-xs text-warm-grey">
                      {conversation.unread} unread · {when(conversation.last_message_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>

      {role === "SUPER_ADMIN" ? (
        <section className="mt-6 rounded-lg border border-gold/40 bg-cream p-5 text-sm text-brown/80">
          <h2 className="font-serif text-lg text-maroon">Moderation and enquiries</h2>
          <p className="mt-2">
            {data.reviews?.pending ?? 0} pending review
            {(data.reviews?.pending ?? 0) === 1 ? "" : "s"} ·{" "}
            {data.enquiries?.new ?? 0} new enquiries ·{" "}
            {data.catalogue?.customers ?? 0} customers ·{" "}
            {data.conversations?.active ?? 0} active conversations (count only).
          </p>
        </section>
      ) : null}
    </div>
  );
}
