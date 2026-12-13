import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { MessageIcon } from "@/components/ui/icons";
import { api, type ConversationSummary, type Envelope } from "@/lib/api";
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

export function MessagesMenu() {
  const { user } = useAuthStore();
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConversationSummary[]>>("/conversations/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
    enabled: Boolean(user),
    refetchInterval: 30_000,
  });

  const recent = useMemo(() => {
    return [...(conversations.data ?? [])]
      .sort((a, b) =>
        (b.last_message_at ?? b.created_at).localeCompare(a.last_message_at ?? a.created_at),
      )
      .slice(0, RECENT_LIMIT);
  }, [conversations.data]);

  const unreadCount = (conversations.data ?? []).reduce(
    (total, item) => total + item.unread_count,
    0,
  );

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

  function nameFor(conversation: ConversationSummary) {
    return user?.role === "ASTROLOGER"
      ? conversation.customer.full_name
      : conversation.astrologer.display_name;
  }

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label={
          unreadCount > 0 ? `Messages, ${unreadCount} unread` : "Messages"
        }
        aria-expanded={open}
        title="Messages"
        className="relative flex h-9 w-9 items-center justify-center rounded-full text-warm-grey hover:bg-cream hover:text-burgundy"
      >
        <MessageIcon className="h-5 w-5" />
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
              Messages
            </p>
            {unreadCount > 0 ? (
              <span className="text-[11px] text-burgundy">{unreadCount} unread</span>
            ) : null}
          </div>

          {conversations.isPending ? (
            <p className="px-4 py-6 text-center text-xs text-warm-grey">Loading…</p>
          ) : conversations.isError ? (
            <p className="px-4 py-6 text-center text-xs text-burgundy">
              Could not load messages.
            </p>
          ) : recent.length === 0 ? (
            <p className="px-4 py-6 text-center text-xs text-warm-grey">
              No conversations yet.
            </p>
          ) : (
            <ul className="max-h-80 divide-y divide-soft-beige overflow-y-auto">
              {recent.map((conversation) => {
                const unread = conversation.unread_count > 0;
                return (
                  <li key={conversation.id}>
                    <Link
                      to={`/messages/${conversation.id}`}
                      onClick={() => setOpen(false)}
                      className={`block px-4 py-2.5 text-sm hover:bg-cream ${
                        unread ? "bg-cream/70" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={
                            unread ? "truncate font-semibold text-maroon" : "truncate text-brown"
                          }
                        >
                          {nameFor(conversation)}
                        </span>
                        <span className="shrink-0 text-[10px] text-warm-grey">
                          {timeLabel(conversation.last_message_at)}
                        </span>
                      </div>
                      <div className="mt-0.5 flex items-center justify-between gap-2">
                        <span className="truncate text-xs text-warm-grey">
                          {conversation.last_message?.body || "No messages yet"}
                        </span>
                        {unread ? (
                          <span className="flex h-4 min-w-4 shrink-0 items-center justify-center rounded-full bg-burgundy px-1 text-[10px] leading-none text-ivory">
                            {conversation.unread_count > 9 ? "9+" : conversation.unread_count}
                          </span>
                        ) : null}
                      </div>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}

          <Link
            to="/messages"
            onClick={() => setOpen(false)}
            className="block border-t border-soft-beige px-4 py-2.5 text-center text-xs font-medium text-burgundy hover:bg-cream"
          >
            Show all messages
          </Link>
        </div>
      ) : null}
    </div>
  );
}
