import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface CustomerProfile {
  date_of_birth: string | null;
  birth_time: string | null;
  birth_place: string;
  gender: string;
  notes: string;
}

const EMPTY: CustomerProfile = {
  date_of_birth: null,
  birth_time: null,
  birth_place: "",
  gender: "",
  notes: "",
};

export function CustomerProfilePage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [draft, setDraft] = useState<CustomerProfile | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const profile = useQuery({
    queryKey: ["customer-profile"],
    queryFn: async () => {
      const response = await api.get<Envelope<CustomerProfile>>("/customers/profile/");
      return response.data.data;
    },
  });

  const current = draft ?? profile.data ?? EMPTY;

  const save = useMutation({
    mutationFn: async (payload: CustomerProfile) => {
      const response = await api.patch<Envelope<CustomerProfile>>(
        "/customers/profile/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: (data) => {
      setDraft(null);
      setNotice("Profile saved.");
      queryClient.setQueryData(["customer-profile"], data);
    },
  });

  function field<K extends keyof CustomerProfile>(key: K, value: CustomerProfile[K]) {
    setDraft({ ...current, [key]: value });
    setNotice(null);
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Profile</p>
        <h1 className="mt-2 font-serif text-3xl">Your profile</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Birth details help your astrologer prepare. They stay private.
        </p>
      </header>

      <section className="surface-card p-5 text-sm">
        <h2 className="font-serif text-lg">Account</h2>
        <p className="mt-2 text-brown/80">{user?.full_name}</p>
        <p className="text-warm-grey">{user?.email}</p>
      </section>

      {profile.isPending ? <LoadingState label="Loading your profile…" /> : null}
      {profile.isError ? (
        <ErrorState message="Profile could not be loaded." onRetry={() => profile.refetch()} />
      ) : null}

      {profile.data || draft ? (
        <form
          className="surface-card grid gap-4 p-5 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate(current);
          }}
        >
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Date of birth</span>
            <input
              type="date"
              value={current.date_of_birth ?? ""}
              onChange={(event) => field("date_of_birth", event.target.value || null)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Time of birth</span>
            <input
              type="time"
              value={current.birth_time ?? ""}
              onChange={(event) => field("birth_time", event.target.value || null)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Place of birth</span>
            <input
              value={current.birth_place}
              onChange={(event) => field("birth_place", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">Gender</span>
            <select
              value={current.gender}
              onChange={(event) => field("gender", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            >
              <option value="">Not set</option>
              <option value="FEMALE">Female</option>
              <option value="MALE">Male</option>
              <option value="OTHER">Other</option>
            </select>
          </label>

          <label className="flex flex-col gap-1 text-sm sm:col-span-2">
            <span className="text-warm-grey">Notes for your astrologer</span>
            <textarea
              rows={3}
              value={current.notes}
              onChange={(event) => field("notes", event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          {save.isError ? (
            <p role="alert" className="text-sm text-red-800 sm:col-span-2">
              {apiErrorMessage(save.error)}
            </p>
          ) : null}
          {notice ? (
            <p className="text-sm text-green-800 sm:col-span-2">{notice}</p>
          ) : null}

          <div className="sm:col-span-2">
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? "Saving…" : "Save profile"}
            </Button>
          </div>
        </form>
      ) : null}
    </div>
  );
}
