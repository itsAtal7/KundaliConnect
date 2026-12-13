import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface AstrologerProfile {
  id: string;
  display_name: string;
  slug: string;
  bio: string;
  experience_years: number;
  languages: string[];
  specialisations: string[];
  consultation_modes: string[];
  verification_status: string;
  is_accepting_bookings: boolean;
  rating_avg: string;
  rating_count: number;
  timezone: string;
  public_email: string;
  whatsapp: string;
  email: string;
  phone: string | null;
}

const MODES = [
  { value: "VIDEO", label: "Video" },
  { value: "PHONE", label: "Phone" },
  { value: "REPORT", label: "Written report" },
];

function splitList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function AstrologerProfilePage() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<AstrologerProfile | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const profile = useQuery({
    queryKey: ["astrologer-self-profile"],
    queryFn: async () => {
      const response = await api.get<Envelope<AstrologerProfile>>("/astrologers/profile/");
      return response.data.data;
    },
  });

  const save = useMutation({
    mutationFn: async (payload: Partial<AstrologerProfile>) => {
      const response = await api.patch<Envelope<AstrologerProfile>>(
        "/astrologers/profile/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: (data) => {
      setDraft(null);
      setNotice("Profile saved.");
      queryClient.setQueryData(["astrologer-self-profile"], data);
    },
  });

  const current = draft ?? profile.data ?? null;

  function field<K extends keyof AstrologerProfile>(key: K, value: AstrologerProfile[K]) {
    if (!current) return;
    setDraft({ ...current, [key]: value });
    setNotice(null);
  }

  function toggleMode(mode: string) {
    if (!current) return;
    const modes = current.consultation_modes.includes(mode)
      ? current.consultation_modes.filter((item) => item !== mode)
      : [...current.consultation_modes, mode];
    field("consultation_modes", modes);
  }

  if (profile.isPending) {
    return <LoadingState label="Loading your astrologer profile…" />;
  }
  if (profile.isError || !current) {
    return (
      <ErrorState
        message="The astrologer profile could not be loaded."
        onRetry={() => profile.refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">Profile</p>
          <h1 className="mt-2 font-serif text-3xl">Public astrologer profile</h1>
          <p className="mt-1 text-sm text-warm-grey">
            Customers see these details on your directory page.
          </p>
        </div>
        <Badge>{current.verification_status.replace(/_/g, " ")}</Badge>
      </header>

      <form
        className="surface-card grid gap-4 p-5 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(current);
        }}
      >
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Display name</span>
          <input
            required
            value={current.display_name}
            onChange={(event) => field("display_name", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Experience (years)</span>
          <input
            type="number"
            min={0}
            value={current.experience_years}
            onChange={(event) => field("experience_years", Number(event.target.value))}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span className="text-warm-grey">Bio</span>
          <textarea
            rows={4}
            value={current.bio}
            onChange={(event) => field("bio", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Languages (comma separated)</span>
          <input
            value={current.languages.join(", ")}
            onChange={(event) => field("languages", splitList(event.target.value))}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Specialisations (comma separated)</span>
          <input
            value={current.specialisations.join(", ")}
            onChange={(event) => field("specialisations", splitList(event.target.value))}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <fieldset className="text-sm sm:col-span-2">
          <legend className="text-warm-grey">Consultation modes</legend>
          <div className="mt-2 flex flex-wrap gap-4">
            {MODES.map((mode) => (
              <label key={mode.value} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={current.consultation_modes.includes(mode.value)}
                  onChange={() => toggleMode(mode.value)}
                  className="h-4 w-4 rounded border-soft-beige accent-burgundy"
                />
                {mode.label}
              </label>
            ))}
          </div>
        </fieldset>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Public email</span>
          <input
            type="email"
            value={current.public_email}
            onChange={(event) => field("public_email", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">WhatsApp</span>
          <input
            value={current.whatsapp}
            onChange={(event) => field("whatsapp", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="text-warm-grey">Timezone</span>
          <input
            value={current.timezone}
            onChange={(event) => field("timezone", event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>

        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input
            type="checkbox"
            checked={current.is_accepting_bookings}
            onChange={(event) => field("is_accepting_bookings", event.target.checked)}
            className="h-4 w-4 rounded border-soft-beige accent-burgundy"
          />
          Accepting new bookings
        </label>

        {save.isError ? (
          <p role="alert" className="text-sm text-red-800 sm:col-span-2">
            {apiErrorMessage(save.error)}
          </p>
        ) : null}
        {notice ? <p className="text-sm text-green-800 sm:col-span-2">{notice}</p> : null}

        <div className="sm:col-span-2">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save profile"}
          </Button>
        </div>
      </form>
    </div>
  );
}
