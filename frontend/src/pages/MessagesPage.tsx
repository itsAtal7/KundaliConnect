import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { CallOverlay } from "@/components/chat/CallOverlay";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import {
  CloseIcon,
  PaperclipIcon,
  PhoneIcon,
  SendIcon,
  VideoIcon,
} from "@/components/ui/icons";
import {
  api,
  apiErrorMessage,
  type ChatMessage,
  type ConversationSummary,
  type Envelope,
} from "@/lib/api";
import { useChatCall } from "@/lib/chatCall";
import { useAuthStore } from "@/store/auth";

type SocketState = "offline" | "connecting" | "live";

function lastSeenLabel(value: string | null) {
  if (!value) return "Offline";
  const seen = new Date(value);
  if (Number.isNaN(seen.getTime())) return "Offline";
  const sameDay = seen.toDateString() === new Date().toDateString();
  return sameDay
    ? `Last seen ${seen.toLocaleTimeString("en-IN", { timeStyle: "short" })}`
    : `Last seen ${seen.toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`;
}

function dayLabel(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (date.toDateString() === today.toDateString()) return "Today";
  if (date.toDateString() === yesterday.toDateString()) return "Yesterday";
  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function messageForUser(message: ChatMessage, userId: string): ChatMessage {
  return { ...message, is_mine: message.sender_id === userId };
}

interface TicketPayload {
  ticket: string;
  expires_in: number;
  ws_url: string;
}

export function MessagesPage() {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuthStore();
  const [liveMessages, setLiveMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [socketState, setSocketState] = useState<SocketState>("offline");
  const [counterpartOnline, setCounterpartOnline] = useState(false);
  const [counterpartLastSeen, setCounterpartLastSeen] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const readRef = useRef<string | null>(null);
  const [pageVisible, setPageVisible] = useState(true);

  const call = useChatCall((message) => {
    const socket = socketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(message));
    return true;
  }, user?.id);
  const callRef = useRef(call);
  callRef.current = call;

  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const response = await api.get<Envelope<ConversationSummary[]>>("/conversations/", {
        params: { page_size: 50 },
      });
      return response.data.data;
    },
    enabled: Boolean(user),
  });

  const thread = useQuery({
    queryKey: ["conversation-messages", conversationId],
    queryFn: async () => {
      const response = await api.get<Envelope<ChatMessage[]>>(
        `/conversations/${conversationId}/messages/`,
      );
      return response.data.data;
    },
    enabled: Boolean(user && conversationId),
  });

  const selected = conversations.data?.find((item) => item.id === conversationId) ?? null;

  useEffect(() => {
    if (!selected) return;
    setCounterpartOnline(selected.counterpart_is_online);
    setCounterpartLastSeen(selected.counterpart_last_seen_at);
  }, [selected]);

  const messages = useMemo(() => {
    const map = new Map<string, ChatMessage>();
    for (const message of thread.data ?? []) map.set(message.id, message);
    for (const message of liveMessages) {
      if (!map.has(message.id)) map.set(message.id, message);
    }
    return [...map.values()].sort((a, b) => a.created_at.localeCompare(b.created_at));
  }, [thread.data, liveMessages]);

  useEffect(() => {
    function sync() {
      setPageVisible(document.visibilityState !== "hidden");
    }
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => document.removeEventListener("visibilitychange", sync);
  }, []);

  useEffect(() => {
    setLiveMessages([]);
    setDraft("");
    setFile(null);
    readRef.current = null;
    if (fileInputRef.current) fileInputRef.current.value = "";
    setError(null);
    setCounterpartOnline(false);
    setCounterpartLastSeen(null);
    callRef.current.hangup();
  }, [conversationId]);

  useEffect(() => {
    if (!conversationId || !user) return;
    let cancelled = false;
    let socket: WebSocket | null = null;
    setSocketState("connecting");

    void (async () => {
      try {
        const response = await api.post<Envelope<TicketPayload>>("/chat/ws-ticket/", {
          conversation_id: conversationId,
        });
        if (cancelled) return;
        const protocol = window.location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(
          `${protocol}://${window.location.host}${response.data.data.ws_url}`,
        );
        socketRef.current = socket;
        socket.onopen = () => {
          if (!cancelled) setSocketState("live");
        };
        socket.onmessage = (event) => {
          const payload = JSON.parse(event.data) as {
            type: string;
            message?: ChatMessage;
            detail?: string;
            user_id?: string;
            status?: string;
            from_user_id?: string;
            from_name?: string;
            payload?: Record<string, unknown>;
          };
          if (payload.type.startsWith("call.")) {
            callRef.current.handleSignal(payload);
            return;
          }
          if (payload.type === "message.created" && payload.message) {
            const incoming = messageForUser(payload.message, user.id);
            setLiveMessages((current) =>
              current.some((item) => item.id === incoming.id)
                ? current
                : [...current, incoming],
            );
          }
          if (payload.type === "presence" && payload.user_id) {
            if (payload.user_id !== user.id) {
              const online = payload.status === "online";
              setCounterpartOnline(online);
              setCounterpartLastSeen(online ? null : new Date().toISOString());
            }
          }
          if (payload.type === "message.read") {
            void queryClient.invalidateQueries({
              queryKey: ["conversation-messages", conversationId],
            });
          }
          if (payload.type === "error" && payload.detail) {
            setError(payload.detail);
          }
        };
        socket.onclose = () => {
          if (socketRef.current === socket) socketRef.current = null;
          if (!cancelled) setSocketState("offline");
        };
      } catch {
        if (!cancelled) setSocketState("offline");
      }
    })();

    return () => {
      cancelled = true;
      if (socketRef.current === socket) socketRef.current = null;
      socket?.close();
    };
  }, [conversationId, user, queryClient]);

  useEffect(() => {
    if (!conversationId || !pageVisible) return;
    const incoming = [...messages].reverse().find((item) => !item.is_mine);
    if (!incoming) return;
    if (readRef.current === incoming.id) return;
    readRef.current = incoming.id;
    void api
      .post(`/conversations/${conversationId}/read/`, {})
      .then(() => {
        void queryClient.invalidateQueries({ queryKey: ["conversations"] });
        void queryClient.invalidateQueries({ queryKey: ["unread-count"] });
      })
      .catch(() => {
        readRef.current = null;
      });
  }, [conversationId, messages, pageVisible, queryClient]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length]);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!conversationId || !user) return;
    if (!draft.trim() && !file) return;
    setSending(true);
    setError(null);
    try {
      let attachmentId: string | undefined;
      if (file) {
        const form = new FormData();
        form.append("file", file);
        const uploaded = await api.post<Envelope<{ id: string }>>(
          `/conversations/${conversationId}/attachments/`,
          form,
        );
        attachmentId = uploaded.data.data.id;
      }
      const response = await api.post<Envelope<ChatMessage>>(
        `/conversations/${conversationId}/messages/`,
        { body: draft, attachment_id: attachmentId },
      );
      const sent = messageForUser(response.data.data, user.id);
      setLiveMessages((current) =>
        current.some((item) => item.id === sent.id) ? current : [...current, sent],
      );
      setDraft("");
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSending(false);
    }
  }

  async function openAttachment(url: string | null) {
    if (!url) return;
    try {
      const response = await api.get(url.replace("/api/v1", ""), {
        responseType: "blob",
      });
      const objectUrl = URL.createObjectURL(response.data as Blob);
      window.open(objectUrl, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  }

  if (!user) {
    return (
      <div className="container-page py-16 text-center">
        <p className="text-sm text-brown/80">Sign in to open your messages.</p>
        <Link to="/login" className="mt-3 inline-block text-burgundy underline">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="container-page py-8">
      <CallOverlay call={call} />
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Messages</p>
          <h1 className="mt-2 font-serif text-3xl">Private conversations</h1>
          <p className="mt-1 text-sm text-warm-grey">
            Only you and your astrologer can read these messages.
          </p>
        </div>
        <Link to="/dashboard" className="text-sm text-burgundy underline">
          Dashboard
        </Link>
      </header>

      <div className="mt-6 grid gap-5 lg:grid-cols-[320px_1fr]">
        <aside
          className={`surface-card p-3 ${conversationId ? "hidden lg:block" : "block"}`}
        >
          {conversations.isPending ? <LoadingState label="Loading conversations…" /> : null}
          {conversations.isError ? (
            <ErrorState
              message="Conversations could not be loaded."
              onRetry={() => conversations.refetch()}
            />
          ) : null}
          {conversations.data && conversations.data.length === 0 ? (
            <p className="p-3 text-sm text-warm-grey">
              No conversations yet. Open an astrologer's profile and choose
              “Message astrologer” to start one.
            </p>
          ) : null}
          <ul className="divide-y divide-soft-beige">
            {(conversations.data ?? []).map((conversation) => {
              const counterpart =
                user.role === "ASTROLOGER"
                  ? conversation.customer.full_name
                  : conversation.astrologer.display_name;
              const active = conversation.id === conversationId;
              return (
                <li key={conversation.id}>
                  <button
                    type="button"
                    onClick={() => navigate(`/messages/${conversation.id}`)}
                    className={`w-full px-3 py-3 text-left ${
                      active ? "rounded-md bg-cream" : "hover:bg-cream/60"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 text-sm font-medium text-maroon">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            conversation.counterpart_is_online ? "bg-green-600" : "bg-warm-grey/40"
                          }`}
                          aria-hidden="true"
                        />
                        {counterpart}
                      </span>
                      {conversation.unread_count > 0 ? (
                        <span className="rounded-full bg-burgundy px-1.5 py-0.5 text-[10px] text-ivory">
                          {conversation.unread_count}
                        </span>
                      ) : null}
                    </div>
                    <p className="truncate text-xs text-warm-grey">
                      {conversation.subject || "Conversation"}
                    </p>
                    <p className="truncate text-xs text-brown/70">
                      {conversation.last_message?.body || "No messages yet"}
                    </p>
                  </button>
                </li>
              );
            })}
          </ul>
        </aside>

        <section className="surface-card flex min-h-[60vh] max-h-[calc(100vh-9rem)] flex-col overflow-hidden">
          {!conversationId ? (
            <div className="flex flex-1 items-center justify-center p-6">
              <EmptyState
                title="Choose a conversation"
                hint="Your threads are listed on the left."
              />
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-soft-beige px-4 py-3">
                <div>
                  <button
                    type="button"
                    onClick={() => navigate("/messages")}
                    className="mr-2 text-xs text-burgundy underline lg:hidden"
                  >
                    Back
                  </button>
                  <span className="text-sm font-medium">
                    {selected
                      ? user.role === "ASTROLOGER"
                        ? selected.customer.full_name
                        : selected.astrologer.display_name
                      : "Conversation"}
                    {selected ? (
                      <span
                        className="ml-2 inline-flex items-center gap-1 align-middle text-xs font-normal text-warm-grey"
                        aria-live="polite"
                      >
                        <span
                          className={`h-2 w-2 rounded-full ${
                            counterpartOnline ? "bg-green-600" : "bg-warm-grey/40"
                          }`}
                          aria-hidden="true"
                        />
                        {counterpartOnline ? "Online" : lastSeenLabel(counterpartLastSeen)}
                      </span>
                    ) : null}
                  </span>
                  <p className="text-xs text-warm-grey">{selected?.subject}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void call.start("audio")}
                    disabled={socketState !== "live" || call.phase !== "idle"}
                    aria-label="Start audio call"
                    title="Audio call"
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-soft-beige text-burgundy hover:bg-cream disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <PhoneIcon className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => void call.start("video")}
                    disabled={socketState !== "live" || call.phase !== "idle"}
                    aria-label="Start video call"
                    title="Video call"
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-soft-beige text-burgundy hover:bg-cream disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <VideoIcon className="h-4 w-4" />
                  </button>
                  <span className="text-xs text-warm-grey">
                    {socketState === "live"
                      ? "Live"
                      : socketState === "connecting"
                        ? "Connecting…"
                        : "REST mode"}
                  </span>
                </div>
              </div>

              <div className="min-h-0 flex-1 space-y-2 overflow-y-auto overscroll-contain bg-[#f4ebdc] px-3 py-4 sm:px-4">
                {thread.isPending ? <LoadingState label="Loading messages…" /> : null}
                {thread.isError ? (
                  <ErrorState
                    message="Messages could not be loaded."
                    onRetry={() => thread.refetch()}
                  />
                ) : null}
                {messages.length === 0 && !thread.isPending ? (
                  <p className="text-sm text-warm-grey">No messages yet. Say hello.</p>
                ) : null}
                {messages.map((message, index) => {
                  const previous = messages[index - 1];
                  const showDay =
                    !previous ||
                    new Date(previous.created_at).toDateString() !==
                      new Date(message.created_at).toDateString();
                  return (
                    <div key={message.id}>
                      {showDay ? (
                        <div className="my-3 flex justify-center">
                          <span className="rounded-full bg-white/80 px-3 py-1 text-[10px] font-medium uppercase tracking-wide text-warm-grey shadow-sm">
                            {dayLabel(message.created_at)}
                          </span>
                        </div>
                      ) : null}
                      {message.message_type === "SYSTEM" ? (
                        <p className="mx-auto my-2 max-w-xl rounded-md bg-cream px-3 py-2 text-center text-xs text-brown/70">
                          {message.body}
                        </p>
                      ) : (
                        <div
                          className={`mt-1 flex ${
                            message.is_mine ? "justify-end" : "justify-start"
                          }`}
                        >
                          <div
                            className={`max-w-[80%] rounded-2xl px-3 py-2 text-sm shadow-sm sm:max-w-[70%] ${
                              message.is_mine
                                ? "rounded-br-md bg-burgundy text-ivory"
                                : "rounded-bl-md border border-soft-beige bg-white text-brown"
                            }`}
                          >
                            {/* {!message.is_mine ? (
                              <p className="mb-0.5 text-xs font-semibold text-maroon">
                                {message.sender_name}
                              </p>
                            ) : null} */}
                            {message.body ? (
                              <p className="whitespace-pre-wrap break-words">
                                {message.body}
                              </p>
                            ) : null}
                            {message.attachment ? (
                              <button
                                type="button"
                                onClick={() =>
                                  void openAttachment(
                                    message.attachment?.download_url ?? null,
                                  )
                                }
                                className={`mt-1 block text-xs underline ${
                                  message.is_mine ? "text-ivory" : "text-burgundy"
                                }`}
                              >
                                {message.attachment.original_name}
                              </button>
                            ) : null}
                            <p
                              className={`mt-1 flex items-center justify-end gap-1 text-[10px] ${
                                message.is_mine ? "text-ivory/70" : "text-warm-grey"
                              }`}
                            >
                              {new Date(message.created_at).toLocaleTimeString(
                                "en-IN",
                                { timeStyle: "short" },
                              )}
                              {message.is_mine ? (
                                <span aria-label={message.read_at ? "Read" : "Sent"}>
                                  {message.read_at ? "✓✓" : "✓"}
                                </span>
                              ) : null}
                            </p>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
                <div ref={bottomRef} />
              </div>

              <form
                onSubmit={send}
                className="shrink-0 border-t border-soft-beige px-4 py-3"
              >
                {error ? <p className="mb-2 text-xs text-burgundy">{error}</p> : null}
                {file ? (
                  <div className="mb-2 flex items-center gap-2 rounded-md bg-cream px-3 py-1.5 text-xs text-brown">
                    <PaperclipIcon className="h-3.5 w-3.5" />
                    <span className="max-w-[220px] truncate">{file.name}</span>
                    <button
                      type="button"
                      onClick={() => {
                        setFile(null);
                        if (fileInputRef.current) fileInputRef.current.value = "";
                      }}
                      aria-label="Remove attachment"
                      className="text-burgundy"
                    >
                      <CloseIcon className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : null}
                <div className="flex items-end gap-2">
                  <label className="flex-1">
                    <span className="sr-only">Message</span>
                    <textarea
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      rows={1}
                      maxLength={4000}
                      placeholder="Write a message…"
                      className="max-h-32 w-full resize-none overflow-y-auto rounded-md border border-soft-beige bg-white px-3 py-2 text-sm leading-6"
                    />
                  </label>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp,application/pdf"
                    onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                    className="sr-only"
                  />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    aria-label="Attach a file"
                    title="Attach a file"
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-soft-beige bg-white text-burgundy hover:bg-cream"
                  >
                    <PaperclipIcon />
                  </button>
                  <button
                    type="submit"
                    disabled={sending || (!draft.trim() && !file)}
                    aria-label="Send message"
                    title="Send"
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-burgundy text-ivory transition-colors hover:bg-maroon disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {sending ? (
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-ivory/40 border-t-ivory" />
                    ) : (
                      <SendIcon />
                    )}
                  </button>
                </div>
              </form>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
