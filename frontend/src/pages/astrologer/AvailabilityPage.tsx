import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface Rule {
  id: string;
  weekday: number;
  start_time: string;
  end_time: string;
  slot_minutes: number;
  mode: string;
  is_active: boolean;
}

interface Block {
  id: string;
  date: string;
  is_unavailable: boolean;
  start_time: string | null;
  end_time: string | null;
  reason: string;
}

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MODES = [
  { value: "VIDEO", label: "Video call" },
  { value: "PHONE", label: "Phone call" },
  { value: "REPORT", label: "Written report" },
];
const SLOTS = [15, 30, 45, 60];

const EMPTY_RULE = {
  weekday: "0",
  start_time: "09:00",
  end_time: "17:00",
  slot_minutes: "30",
  mode: "VIDEO",
};

const EMPTY_BLOCK = {
  date: "",
  start_time: "",
  end_time: "",
  reason: "",
  whole_day: true,
};

function time(value: string): string {
  return value.slice(0, 5);
}

export function AvailabilityPage() {
  const queryClient = useQueryClient();
  const [rule, setRule] = useState(EMPTY_RULE);
  const [block, setBlock] = useState(EMPTY_BLOCK);
  const [error, setError] = useState<string | null>(null);

  const rules = useQuery({
    queryKey: ["astrologer-availability"],
    queryFn: async () => {
      const response = await api.get<Envelope<Rule[]>>("/astrologers/availability/", {
        params: { page_size: 100 },
      });
      return response.data.data;
    },
  });

  const exceptions = useQuery({
    queryKey: ["astrologer-exceptions"],
    queryFn: async () => {
      const response = await api.get<Envelope<Block[]>>("/astrologers/exceptions/", {
        params: { page_size: 100 },
      });
      return response.data.data;
    },
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["astrologer-availability"] });
    void queryClient.invalidateQueries({ queryKey: ["astrologer-exceptions"] });
  }

  const addRule = useMutation({
    mutationFn: async () => {
      await api.post("/astrologers/availability/", {
        weekday: Number(rule.weekday),
        start_time: rule.start_time,
        end_time: rule.end_time,
        slot_minutes: Number(rule.slot_minutes),
        mode: rule.mode,
        is_active: true,
      });
    },
    onSuccess: () => {
      setError(null);
      setRule(EMPTY_RULE);
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const removeRule = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/astrologers/availability/${id}/`);
    },
    onSuccess: () => {
      setError(null);
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const addBlock = useMutation({
    mutationFn: async () => {
      await api.post("/astrologers/exceptions/", {
        date: block.date,
        is_unavailable: true,
        start_time: block.whole_day ? null : block.start_time || null,
        end_time: block.whole_day ? null : block.end_time || null,
        reason: block.reason,
      });
    },
    onSuccess: () => {
      setError(null);
      setBlock(EMPTY_BLOCK);
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const removeBlock = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/astrologers/exceptions/${id}/`);
    },
    onSuccess: () => {
      setError(null);
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Schedule</p>
        <h1 className="mt-2 font-serif text-3xl">Availability</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Set your weekly hours and block dates you cannot take consultations.
        </p>
      </header>

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}

      <section className="surface-card p-5">
        <h2 className="font-serif text-xl">Weekly hours</h2>
        <form
          className="mt-4 grid gap-3 md:grid-cols-6"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            addRule.mutate();
          }}
        >
          <label className="text-sm">
            <span className="block text-warm-grey">Day</span>
            <select
              value={rule.weekday}
              onChange={(event) => setRule({ ...rule, weekday: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            >
              {WEEKDAYS.map((label, index) => (
                <option key={label} value={index}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">Start</span>
            <input
              type="time"
              required
              value={rule.start_time}
              onChange={(event) => setRule({ ...rule, start_time: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            />
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">End</span>
            <input
              type="time"
              required
              value={rule.end_time}
              onChange={(event) => setRule({ ...rule, end_time: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            />
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">Slot</span>
            <select
              value={rule.slot_minutes}
              onChange={(event) => setRule({ ...rule, slot_minutes: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            >
              {SLOTS.map((value) => (
                <option key={value} value={value}>
                  {value} min
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">Mode</span>
            <select
              value={rule.mode}
              onChange={(event) => setRule({ ...rule, mode: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            >
              {MODES.map((mode) => (
                <option key={mode.value} value={mode.value}>
                  {mode.label}
                </option>
              ))}
            </select>
          </label>
          <div className="flex items-end">
            <Button type="submit" disabled={addRule.isPending}>
              Add hours
            </Button>
          </div>
        </form>

        {rules.isPending ? <LoadingState label="Loading hours…" /> : null}
        {rules.isError ? (
          <ErrorState message="Hours could not be loaded." onRetry={() => rules.refetch()} />
        ) : null}
        {rules.data && rules.data.length === 0 ? (
          <p className="mt-4 text-sm text-warm-grey">No weekly hours yet.</p>
        ) : null}
        {rules.data && rules.data.length > 0 ? (
          <div className="mt-4 divide-y divide-soft-beige">
            {rules.data.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                <span className="w-24 font-medium">{WEEKDAYS[item.weekday]}</span>
                <span>
                  {time(item.start_time)}–{time(item.end_time)}
                </span>
                <span className="text-warm-grey">{item.slot_minutes} min</span>
                <span className="text-warm-grey">
                  {MODES.find((mode) => mode.value === item.mode)?.label ?? item.mode}
                </span>
                <button
                  type="button"
                  onClick={() => removeRule.mutate(item.id)}
                  className="ml-auto text-xs text-burgundy underline"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        ) : null}
      </section>

      <section className="surface-card p-5">
        <h2 className="font-serif text-xl">Date blocks</h2>
        <p className="mt-1 text-sm text-warm-grey">
          Block a full day or a time range. Blocked time is never offered to customers.
        </p>
        <form
          className="mt-4 grid gap-3 md:grid-cols-5"
          onSubmit={(event) => {
            event.preventDefault();
            addBlock.mutate();
          }}
        >
          <label className="text-sm">
            <span className="block text-warm-grey">Date</span>
            <input
              type="date"
              required
              value={block.date}
              onChange={(event) => setBlock({ ...block, date: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            />
          </label>
          <label className="flex items-center gap-2 pt-5 text-sm">
            <input
              type="checkbox"
              checked={block.whole_day}
              onChange={(event) => setBlock({ ...block, whole_day: event.target.checked })}
              className="h-4 w-4 accent-burgundy"
            />
            Whole day
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">From</span>
            <input
              type="time"
              disabled={block.whole_day}
              value={block.start_time}
              onChange={(event) => setBlock({ ...block, start_time: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2 disabled:opacity-50"
            />
          </label>
          <label className="text-sm">
            <span className="block text-warm-grey">To</span>
            <input
              type="time"
              disabled={block.whole_day}
              value={block.end_time}
              onChange={(event) => setBlock({ ...block, end_time: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2 disabled:opacity-50"
            />
          </label>
          <div className="flex items-end">
            <Button type="submit" disabled={addBlock.isPending}>
              Block date
            </Button>
          </div>
          <label className="text-sm md:col-span-5">
            <span className="block text-warm-grey">Reason (optional)</span>
            <input
              value={block.reason}
              onChange={(event) => setBlock({ ...block, reason: event.target.value })}
              className="mt-1 w-full rounded-md border border-soft-beige bg-white px-2 py-2"
            />
          </label>
        </form>

        {exceptions.isPending ? <LoadingState label="Loading blocks…" /> : null}
        {exceptions.isError ? (
          <ErrorState message="Blocks could not be loaded." onRetry={() => exceptions.refetch()} />
        ) : null}
        {exceptions.data && exceptions.data.length === 0 ? (
          <EmptyState title="No blocked dates" hint="Your weekly hours apply on every other day." />
        ) : null}
        {exceptions.data && exceptions.data.length > 0 ? (
          <div className="mt-4 divide-y divide-soft-beige">
            {exceptions.data.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                <span className="font-medium">{item.date}</span>
                <span className="text-warm-grey">
                  {item.start_time && item.end_time
                    ? `${time(item.start_time)}–${time(item.end_time)}`
                    : "Whole day"}
                </span>
                <span className="text-warm-grey">{item.reason}</span>
                <button
                  type="button"
                  onClick={() => removeBlock.mutate(item.id)}
                  className="ml-auto text-xs text-burgundy underline"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}
