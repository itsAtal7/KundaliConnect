import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  apiErrorMessage,
  type AppNotification,
  type Envelope,
  type NotificationPreference,
} from "@/lib/api";

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const notifications = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => {
      const response = await api.get<Envelope<AppNotification[]>>("/notifications/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
  });

  const preferences = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: async () => {
      const response = await api.get<Envelope<NotificationPreference>>(
        "/notification-preferences/",
      );
      return response.data.data;
    },
  });

  const savePreferences = useMutation({
    mutationFn: async (payload: Partial<NotificationPreference>) => {
      const response = await api.patch<Envelope<NotificationPreference>>(
        "/notification-preferences/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["notification-preferences"] }),
  });

  // Opening this page means the list has been seen, so clear the unread badge
  // without a button click.
  const markedRef = useRef("");
  useEffect(() => {
    const unread = (notifications.data ?? []).filter((item) => !item.is_read);
    if (unread.length === 0) return;
    const ids = unread.map((item) => item.id).join(",");
    if (markedRef.current === ids) return;
    markedRef.current = ids;
    void api
      .post("/notifications/read-all/")
      .then(() => {
        void queryClient.invalidateQueries({ queryKey: ["notifications"] });
        void queryClient.invalidateQueries({ queryKey: ["unread-count"] });
        void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      })
      .catch(() => {
        markedRef.current = "";
      });
  }, [notifications.data, queryClient]);


  return (
    <div className="container-page max-w-4xl py-10">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Notifications</p>
          <h1 className="mt-2 font-serif text-3xl">Your updates</h1>
          <p className="mt-1 text-sm text-warm-grey">
            Booking, order, pooja, payment and chat updates. Payment and security mail is
            always sent.
          </p>
        </div>
        <Link to="/dashboard" className="self-center text-sm text-burgundy underline">
          Dashboard
        </Link>
      </header>

      <section className="surface-card mt-6 p-5 text-sm">
        <h2 className="font-serif text-lg">Email and WhatsApp</h2>
        {preferences.isPending ? <p className="mt-2 text-warm-grey">Loading…</p> : null}
        {preferences.data ? (
          <div className="mt-3 space-y-2">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={preferences.data.email_enabled}
                onChange={(event) =>
                  savePreferences.mutate({ email_enabled: event.target.checked })
                }
                className="h-4 w-4 rounded border-soft-beige accent-burgundy"
              />
              Email me about messages and product updates
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={preferences.data.whatsapp_enabled}
                onChange={(event) =>
                  savePreferences.mutate({ whatsapp_enabled: event.target.checked })
                }
                className="h-4 w-4 rounded border-soft-beige accent-burgundy"
              />
              WhatsApp me where a provider is configured
            </label>
            {savePreferences.isError ? (
              <p className="text-xs text-burgundy">
                {apiErrorMessage(savePreferences.error)}
              </p>
            ) : null}
          </div>
        ) : null}
      </section>

      {notifications.isPending ? <LoadingState label="Loading notifications…" /> : null}
      {notifications.isError ? (
        <ErrorState
          message="Notifications could not be loaded."
          onRetry={() => notifications.refetch()}
        />
      ) : null}
      {notifications.data && notifications.data.length === 0 ? (
        <p className="mt-8 text-sm text-warm-grey">You have no notifications yet.</p>
      ) : null}

      <ul className="mt-6 space-y-3">
        {(notifications.data ?? []).map((item) => (
          <li
            key={item.id}
            className={
              item.is_read
                ? "rounded-lg border border-soft-beige bg-white/50 p-4"
                : "rounded-lg border border-gold/50 bg-cream p-4"
            }
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-sm font-medium text-maroon">{item.title}</p>
                {item.body ? (
                  <p className="mt-1 text-sm text-brown/80">{item.body}</p>
                ) : null}
                <p className="mt-1 text-xs text-warm-grey">
                  {new Date(item.created_at).toLocaleString("en-IN", {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </p>
              </div>
            </div>
            {typeof item.data.conversation_id === "string" ? (
              <Link
                to={`/messages/${item.data.conversation_id}`}
                className="mt-2 inline-block text-xs text-burgundy underline"
              >
                Open conversation
              </Link>
            ) : null}
            {typeof item.data.astrologer_slug === "string" ? (
              <Link
                to={`/astrologers/${item.data.astrologer_slug}`}
                className="mt-2 inline-block text-xs text-burgundy underline"
              >
                Open your public page
              </Link>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
