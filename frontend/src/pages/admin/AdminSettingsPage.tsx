import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface PlatformSettings {
  site_name: string;
  tagline: string;
  support_email: string;
  support_phone: string;
  whatsapp_number: string;
  instagram_url: string;
  address: string;
  booking_hold_minutes: number;
  consultation_cancel_hours: number;
  hero_title: string;
  hero_subtitle: string;
  trust_stats: Record<string, unknown>;
}

export function AdminSettingsPage() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<PlatformSettings | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const settings = useQuery({
    queryKey: ["admin-settings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PlatformSettings>>("/settings/admin/");
      return response.data.data;
    },
  });

  const save = useMutation({
    mutationFn: async (payload: PlatformSettings) => {
      const response = await api.patch<Envelope<PlatformSettings>>(
        "/settings/admin/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: (data) => {
      setDraft(null);
      setNotice("Settings saved.");
      queryClient.setQueryData(["admin-settings"], data);
      void queryClient.invalidateQueries({ queryKey: ["public-settings"] });
    },
  });

  const current = draft ?? settings.data ?? null;

  function field<K extends keyof PlatformSettings>(key: K, value: PlatformSettings[K]) {
    if (!current) return;
    setDraft({ ...current, [key]: value });
    setNotice(null);
  }

  if (settings.isPending) return <LoadingState label="Loading platform settings…" />;
  if (settings.isError || !current) {
    return (
      <ErrorState
        message="Platform settings could not be loaded."
        onRetry={() => settings.refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Settings</p>
        <h1 className="mt-2 font-serif text-3xl">Platform settings</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Public site details and booking rules. Changes are written to the audit log.
        </p>
      </header>

      <form
        className="surface-card grid gap-4 p-5 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(current);
        }}
      >
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Site name</span>
          <input
            value={current.site_name}
            onChange={(event) => field("site_name", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Tagline</span>
          <input
            value={current.tagline}
            onChange={(event) => field("tagline", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span className="text-warm-grey">Homepage headline (blank = default)</span>
          <input
            value={current.hero_title}
            onChange={(event) => field("hero_title", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span className="text-warm-grey">Homepage intro (blank = default)</span>
          <textarea
            rows={3}
            value={current.hero_subtitle}
            onChange={(event) => field("hero_subtitle", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Support email</span>
          <input
            type="email"
            value={current.support_email}
            onChange={(event) => field("support_email", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Support phone</span>
          <input
            value={current.support_phone}
            onChange={(event) => field("support_phone", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">WhatsApp number</span>
          <input
            value={current.whatsapp_number}
            onChange={(event) => field("whatsapp_number", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Instagram URL</span>
          <input
            value={current.instagram_url}
            onChange={(event) => field("instagram_url", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span className="text-warm-grey">Office address</span>
          <textarea
            rows={2}
            value={current.address}
            onChange={(event) => field("address", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Booking hold (minutes)</span>
          <input
            type="number"
            min={1}
            value={current.booking_hold_minutes}
            onChange={(event) => field("booking_hold_minutes", Number(event.target.value))}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Free cancellation window (hours)</span>
          <input
            type="number"
            min={0}
            value={current.consultation_cancel_hours}
            onChange={(event) =>
              field("consultation_cancel_hours", Number(event.target.value))
            }
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        {save.isError ? (
          <p role="alert" className="text-sm text-red-800 sm:col-span-2">
            {apiErrorMessage(save.error)}
          </p>
        ) : null}
        {notice ? <p className="text-sm text-green-800 sm:col-span-2">{notice}</p> : null}

        <div className="sm:col-span-2">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save settings"}
          </Button>
        </div>
      </form>
    </div>
  );
}
