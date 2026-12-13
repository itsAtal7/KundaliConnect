import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { BellIcon } from "@/components/ui/icons";
import { api, type AppNotification, type Envelope } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

const RECENT_LIMIT = 7;

function timeLabel(value: string | null) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const sameDay = date.toDateString() === new Date().toDateString();
  return sameDay
    ? date.toLocaleTimeString("en-IN", { timeStyle: "short" })
    : date.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

interface NotificationsMenuProps {
  /** Notifications page for the signed-in role. */
  path: string;
}

export function NotificationsMenu({ path }: NotificationsMenuProps) {
  const { user } = useAuthStore();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  const notifications = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => {
      const response = await api.get<Envelope<AppNotification[]>>("/notifications/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
    enabled: Boolean(user),
    refetchInterval: 30_000,
  });

  // Chat messages have their own icon, so the bell ignores them.
  const items = useMemo(
    () => (notifications.data ?? []).filter((item) => item.type !== "chat.message"),
    [notifications.data],
  );

  const recent = useMemo(
    () =>
      [...items]
        .sort((a, b) => b.created_at.localeCompare(a.created_at))
        .slice(0, RECENT_LIMIT),
    [items],
  );

  const unreadCount = items.filter((item) => !item.is_read).length;

  const markRead = useMutation({
    mutationFn: async (id: string) => {
      await api.patch(`/notifications/${id}/read/`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      void queryClient.invalidateQueries({ queryKey: ["unread-count"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  if (!user) return null;

  function openNotification(item: AppNotification) {
    setOpen(false);
    if (!item.is_read) markRead.mutate(item.id);
    const conversationId = item.data?.conversation_id;
    if (typeof conversationId === "string" && conversationId) {
      navigate(`/messages/${conversationId}`);
      return;
    }
    navigate(path);
  }

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : "Notifications"}
        aria-expanded={open}
        title="Notifications"
        className="relative flex h-9 w-9 items-center justify-center rounded-full text-warm-grey hover:bg-cream hover:text-burgundy"
      >
        <BellIcon className="h-5 w-5" />
        {unreadCount > 0 ? (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-burgundy px-1 text-[10px] leading-none text-ivory">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-lg border border-soft-beige bg-white shadow-lg">
          <div className="flex items-center justify-between border-b border-soft-beige px-4 py-2.5">
            <p className="text-xs font-semibold uppercase tracking-wide text-warm-grey">
              Notifications
            </p>
            {unreadCount > 0 ? (
              <span className="text-[11px] text-burgundy">{unreadCount} unread</span>
            ) : null}
          </div>

          {notifications.isPending ? (
            <p className="px-4 py-6 text-center text-xs text-warm-grey">Loading…</p>
          ) : notifications.isError ? (
            <p className="px-4 py-6 text-center text-xs text-burgundy">
              Could not load notifications.
            </p>
          ) : recent.length === 0 ? (
            <p className="px-4 py-6 text-center text-xs text-warm-grey">
              No notifications yet.
            </p>
          ) : (
            <ul className="max-h-80 divide-y divide-soft-beige overflow-y-auto">
              {recent.map((item) => {
                const unread = !item.is_read;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => openNotification(item)}
                      className={`block w-full px-4 py-2.5 text-left hover:bg-cream ${
                        unread ? "bg-cream/70" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={
                            unread
                              ? "truncate text-sm font-semibold text-maroon"
                              : "truncate text-sm text-brown"
                          }
                        >
                          {item.title}
                        </span>
                        <span className="shrink-0 text-[10px] text-warm-grey">
                          {timeLabel(item.created_at)}
                        </span>
                      </div>
                      {item.body ? (
                        <p className="mt-0.5 truncate text-xs text-warm-grey">{item.body}</p>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}

          <Link
            to={path}
            onClick={() => setOpen(false)}
            className="block border-t border-soft-beige px-4 py-2.5 text-center text-xs font-medium text-burgundy hover:bg-cream"
          >
            Show all notifications
          </Link>
        </div>
      ) : null}
    </div>
  );
}
