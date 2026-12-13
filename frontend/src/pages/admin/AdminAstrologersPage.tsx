import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { api, apiErrorMessage, type Envelope } from "@/lib/api";

interface AstrologerRow {
  id: string;
  display_name: string;
  slug: string;
  full_name: string;
  email: string;
  verification_status: string;
  experience_years: number;
  rating_avg: string;
  rating_count: number;
  is_accepting_bookings: boolean;
  is_active: boolean;
  created_at: string;
}

export function AdminAstrologersPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [applied, setApplied] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [newAstrologer, setNewAstrologer] = useState({
    full_name: "",
    email: "",
    phone: "",
    display_name: "",
  });

  const astrologers = useQuery({
    queryKey: ["admin-astrologers", applied],
    queryFn: async () => {
      const response = await api.get<Envelope<AstrologerRow[]>>(
        "/admin/astrologer-profiles/",
        { params: { q: applied || undefined, page_size: 50 } },
      );
      return response.data.data;
    },
  });

  const createAstrologer = useMutation({
    mutationFn: async () => {
      await api.post("/admin/astrologers/", {
        full_name: newAstrologer.full_name.trim(),
        email: newAstrologer.email.trim(),
        phone: newAstrologer.phone.trim() || undefined,
        display_name: newAstrologer.display_name.trim() || undefined,
      });
    },
    onSuccess: async () => {
      setError(null);
      toast.success(`Astrologer ${newAstrologer.email.trim()} created and invited.`);
      setNewAstrologer({ full_name: "", email: "", phone: "", display_name: "" });
      setFormOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["admin-astrologers"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const verify = useMutation({
    mutationFn: async (profile: AstrologerRow) => {
      await api.post(`/admin/astrologer-profiles/${profile.id}/verify/`);
    },
    onSuccess: async () => {
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-astrologers"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Astrologers</p>
        <h1 className="mt-2 font-serif text-3xl">Astrologers</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Verification state, experience and booking availability.
        </p>
      </header>

      <form
        className="flex flex-wrap gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          setApplied(search.trim());
        }}
      >
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search name or email"
          className="min-w-[220px] flex-1 rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
        />
        <Button type="submit" variant="ghost">
          Search
        </Button>
      </form>

      <div className="surface-card p-4">
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm font-medium text-brown">Add an astrologer</p>
          <Button variant="ghost" onClick={() => setFormOpen((open) => !open)}>
            {formOpen ? "Close" : "Add astrologer"}
          </Button>
        </div>
        {formOpen ? (
          <form
            className="mt-3 grid gap-3 md:grid-cols-4"
            onSubmit={(event) => {
              event.preventDefault();
              createAstrologer.mutate();
            }}
          >
            {(
              [
                ["full_name", "Full name", true],
                ["email", "Email", true],
                ["phone", "Phone", false],
                ["display_name", "Public display name", false],
              ] as const
            ).map(([key, label, required]) => (
              <label key={key} className="text-sm">
                <span className="block text-warm-grey">{label}</span>
                <input
                  required={required}
                  type={key === "email" ? "email" : "text"}
                  value={newAstrologer[key]}
                  onChange={(event) =>
                    setNewAstrologer({ ...newAstrologer, [key]: event.target.value })
                  }
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
            ))}
            <div className="md:col-span-4">
              <Button type="submit" disabled={createAstrologer.isPending}>
                Create and send invite
              </Button>
            </div>
          </form>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {astrologers.isPending ? <LoadingState label="Loading astrologers…" /> : null}
      {astrologers.isError ? (
        <ErrorState
          message="Astrologers could not be loaded."
          onRetry={() => astrologers.refetch()}
        />
      ) : null}
      {astrologers.data && astrologers.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">
          No astrologer profiles yet. Create an astrologer account here or from the Users
          screen.
        </div>
      ) : null}

      {astrologers.data && astrologers.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Verification</th>
                <th className="px-4 py-3">Experience</th>
                <th className="px-4 py-3">Rating</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {astrologers.data.map((profile) => (
                <tr key={profile.id}>
                  <td className="px-4 py-3">
                    {profile.display_name}
                    <span className="block text-xs text-warm-grey">
                      {profile.is_accepting_bookings ? "Accepting bookings" : "Paused"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-warm-grey">{profile.email}</td>
                  <td className="px-4 py-3 capitalize">
                    {profile.verification_status.replace(/_/g, " ").toLowerCase()}
                  </td>
                  <td className="px-4 py-3">{profile.experience_years} years</td>
                  <td className="px-4 py-3">
                    {Number(profile.rating_avg) > 0
                      ? `${profile.rating_avg} (${profile.rating_count})`
                      : "No reviews"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {profile.verification_status === "VERIFIED" ? (
                      <span className="text-xs text-warm-grey">Verified</span>
                    ) : (
                      <Button
                        variant="ghost"
                        disabled={verify.isPending}
                        onClick={() => verify.mutate(profile)}
                      >
                        Verify
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
