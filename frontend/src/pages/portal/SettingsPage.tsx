import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  api,
  apiErrorMessage,
  type Envelope,
  type NotificationPreference,
  type PublicSettings,
} from "@/lib/api";
import { ROLE_LABEL } from "@/lib/roles";
import { useAuthStore, type AuthUser } from "@/store/auth";

type ContactSettings = Pick<
  PublicSettings,
  "support_email" | "support_phone" | "whatsapp_number" | "address"
>;

function PlatformContactSettingsSection() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<ContactSettings | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const settings = useQuery({
    queryKey: ["platform-contact-settings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PublicSettings>>("/settings/admin/");
      return response.data.data;
    },
  });
  const save = useMutation({
    mutationFn: async (payload: ContactSettings) => {
      const response = await api.patch<Envelope<PublicSettings>>(
        "/settings/admin/",
        payload,
      );
      return response.data.data;
    },
    onSuccess: async (data) => {
      setDraft(null);
      setNotice("Public contact details saved.");
      queryClient.setQueryData(["platform-contact-settings"], data);
      await queryClient.invalidateQueries({ queryKey: ["public-settings"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-settings"] });
    },
  });
  const current = draft ?? settings.data;

  if (settings.isPending) return <LoadingState label="Loading public contact details…" />;
  if (settings.isError || !current) {
    return (
      <ErrorState
        message="Public contact details could not be loaded."
        onRetry={() => settings.refetch()}
      />
    );
  }

  function update<K extends keyof ContactSettings>(key: K, value: ContactSettings[K]) {
    if (!current) return;
    setDraft({ ...current, [key]: value });
    setNotice(null);
  }

  return (
    <form
      className="surface-card grid gap-4 p-5 sm:grid-cols-2"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(current);
      }}
    >
      <div className="sm:col-span-2">
        <h2 className="font-serif text-lg">Public contact details</h2>
        <p className="mt-1 text-sm text-warm-grey">
          These details appear on the public contact page and site footer.
        </p>
      </div>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-warm-grey">Support email</span>
        <input
          required
          type="email"
          value={current.support_email}
          onChange={(event) => update("support_email", event.target.value)}
          className="rounded-md border border-soft-beige bg-white px-3 py-2"
        />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-warm-grey">Support phone</span>
        <input
          value={current.support_phone}
          onChange={(event) => update("support_phone", event.target.value)}
          className="rounded-md border border-soft-beige bg-white px-3 py-2"
        />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-warm-grey">WhatsApp number</span>
        <input
          value={current.whatsapp_number}
          onChange={(event) => update("whatsapp_number", event.target.value)}
          className="rounded-md border border-soft-beige bg-white px-3 py-2"
        />
      </label>
      <label className="flex flex-col gap-1 text-sm sm:col-span-2">
        <span className="text-warm-grey">Office address</span>
        <textarea
          rows={2}
          value={current.address}
          onChange={(event) => update("address", event.target.value)}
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
          {save.isPending ? "Saving…" : "Save public contact details"}
        </Button>
      </div>
    </form>
  );
}

function ProfilePhotoSection() {
  const user = useAuthStore((state) => state.user);
  const inputRef = useRef<HTMLInputElement>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const upload = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("avatar", file);
      const response = await api.post<Envelope<{ avatar_url: string }>>(
        "/auth/avatar/",
        form,
      );
      return response.data.data.avatar_url;
    },
    onSuccess: (avatarUrl) => {
      if (user) useAuthStore.setState({ user: { ...user, avatar_url: avatarUrl } });
      setNotice("Profile photo updated.");
      setError(null);
      if (inputRef.current) inputRef.current.value = "";
    },
    onError: (err) => {
      setError(apiErrorMessage(err));
      setNotice(null);
    },
  });

  const remove = useMutation({
    mutationFn: async () => {
      await api.delete("/auth/avatar/");
    },
    onSuccess: () => {
      if (user) useAuthStore.setState({ user: { ...user, avatar_url: null } });
      setNotice("Profile photo removed.");
      setError(null);
    },
    onError: (err) => {
      setError(apiErrorMessage(err));
      setNotice(null);
    },
  });

  return (
    <section className="surface-card p-5 text-sm">
      <h2 className="font-serif text-lg">Profile photo</h2>
      <p className="mt-1 text-warm-grey">
        A JPG, PNG or WebP image up to 2 MB. Astrologers also see it on their public profile.
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        {user?.avatar_url ? (
          <img
            src={user.avatar_url}
            alt="Your profile photo"
            className="h-20 w-20 rounded-full border border-gold/40 object-cover"
          />
        ) : (
          <div className="flex h-20 w-20 items-center justify-center rounded-full border border-gold/40 bg-cream font-serif text-2xl text-maroon">
            {user?.full_name.slice(0, 1) ?? "?"}
          </div>
        )}
        <div className="space-y-2">
          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) upload.mutate(file);
            }}
            disabled={upload.isPending || remove.isPending}
            className="block text-sm text-brown file:mr-3 file:rounded-md file:border file:border-soft-beige file:bg-white file:px-3 file:py-1.5 file:text-sm file:text-brown"
          />
          {upload.isPending ? <p className="text-xs text-warm-grey">Uploading…</p> : null}
          {user?.avatar_url ? (
            <Button
              type="button"
              variant="ghost"
              disabled={upload.isPending || remove.isPending}
              onClick={() => remove.mutate()}
            >
              {remove.isPending ? "Removing…" : "Remove photo"}
            </Button>
          ) : null}
        </div>
      </div>
      {error ? (
        <p role="alert" className="mt-3 text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {notice ? <p className="mt-3 text-sm text-green-800">{notice}</p> : null}
    </section>
  );
}

/** Account settings shared by the customer, astrologer and admin portals. */
export function AccountSettingsPage() {
  const user = useAuthStore((state) => state.user);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [nameNotice, setNameNotice] = useState<string | null>(null);

  const saveName = useMutation({
    mutationFn: async (fullName: string) => {
      const response = await api.patch<Envelope<AuthUser>>("/auth/me/", {
        full_name: fullName,
      });
      return response.data.data;
    },
    onSuccess: (data) => {
      useAuthStore.setState({ user: data });
      setNameDraft(null);
      setNameNotice("Name updated.");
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
  });

  const changePassword = useMutation({
    mutationFn: async () => {
      await api.post("/auth/change-password/", {
        current_password: currentPassword,
        new_password: newPassword,
      });
    },
    onSuccess: () => {
      setCurrentPassword("");
      setNewPassword("");
      setNotice("Password changed.");
      setError(null);
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  function onPasswordSubmit(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    changePassword.mutate();
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Settings</p>
        <h1 className="mt-2 font-serif text-3xl">Account settings</h1>
      </header>

      <ProfilePhotoSection />

      <section className="surface-card p-5 text-sm">
        <h2 className="font-serif text-lg">Account</h2>
        {user?.role === "ASTROLOGER" ? (
          <form
            className="mt-3 max-w-md space-y-2"
            onSubmit={(event) => {
              event.preventDefault();
              setNameNotice(null);
              saveName.mutate((nameDraft ?? user.full_name).trim());
            }}
          >
            <div className="flex flex-col gap-1">
              <label htmlFor="account-name" className="text-xs uppercase tracking-wide text-warm-grey">
                Name
              </label>
              <div className="flex items-center gap-2">
                <input
                  id="account-name"
                  required
                  maxLength={150}
                  value={nameDraft ?? user.full_name}
                  onChange={(event) => setNameDraft(event.target.value)}
                  className="min-w-0 flex-1 rounded-md border border-soft-beige bg-white px-3 py-2"
                />
                <Button type="submit" disabled={saveName.isPending}>
                  {saveName.isPending ? "Saving…" : "Save name"}
                </Button>
              </div>
            </div>
            <p className="text-xs text-warm-grey">
              To change the name customers see on your public profile, edit the display name in
              your profile page.
            </p>
            {saveName.isError ? (
              <p role="alert" className="text-sm text-red-800">
                {apiErrorMessage(saveName.error)}
              </p>
            ) : null}
            {nameNotice ? <p className="text-sm text-green-800">{nameNotice}</p> : null}
          </form>
        ) : null}
        <dl className="mt-3 grid gap-2 sm:grid-cols-2">
          {user?.role === "ASTROLOGER" ? null : (
            <div>
              <dt className="text-xs uppercase tracking-wide text-warm-grey">Name</dt>
              <dd>{user?.full_name}</dd>
            </div>
          )}
          <div>
            <dt className="text-xs uppercase tracking-wide text-warm-grey">Email</dt>
            <dd>{user?.email}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase tracking-wide text-warm-grey">Role</dt>
            <dd>{user ? ROLE_LABEL[user.role] : "—"}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase tracking-wide text-warm-grey">Email status</dt>
            <dd>{user?.is_email_verified ? "Verified" : "Not verified"}</dd>
          </div>
        </dl>
      </section>

      {user?.role === "ASTROLOGER" ? <PlatformContactSettingsSection /> : null}

      <section className="surface-card p-5 text-sm">
        <h2 className="font-serif text-lg">Notifications</h2>
        {preferences.isPending ? <LoadingState label="Loading preferences…" /> : null}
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
          </div>
        ) : null}
      </section>

      <form className="surface-card space-y-4 p-5 text-sm" onSubmit={onPasswordSubmit}>
        <h2 className="font-serif text-lg">Change password</h2>
        <label className="flex flex-col gap-1">
          <span className="text-warm-grey">Current password</span>
          <input
            required
            type="password"
            autoComplete="current-password"
            value={currentPassword}
            onChange={(event) => setCurrentPassword(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-warm-grey">New password</span>
          <input
            required
            type="password"
            minLength={8}
            autoComplete="new-password"
            value={newPassword}
            onChange={(event) => setNewPassword(event.target.value)}
            className="rounded-md border border-soft-beige bg-white px-3 py-2"
          />
        </label>
        {error ? (
          <p role="alert" className="text-sm text-red-800">
            {error}
          </p>
        ) : null}
        {notice ? <p className="text-sm text-green-800">{notice}</p> : null}
        <Button type="submit" disabled={changePassword.isPending}>
          {changePassword.isPending ? "Saving…" : "Change password"}
        </Button>
      </form>
    </div>
  );
}
