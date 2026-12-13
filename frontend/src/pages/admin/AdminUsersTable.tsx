import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import { api, apiErrorMessage, type Envelope, type Role } from "@/lib/api";

export interface AdminUserRow {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  role: Role;
  is_active: boolean;
  is_email_verified: boolean;
  created_at: string;
  last_login_at: string | null;
}

const ROLE_LABELS: Record<Role, string> = {
  SUPER_ADMIN: "Super Admin",
  ASTROLOGER: "Astrologer",
  CUSTOMER: "Customer",
};

/** Shared user table used by the Customers and Users screens. */
export function AdminUsersTable({ role }: { role?: Role }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [applied, setApplied] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [newUser, setNewUser] = useState({
    full_name: "",
    email: "",
    phone: "",
    role: "CUSTOMER",
    password: "",
  });

  const users = useQuery({
    queryKey: ["admin-users", role ?? "all", applied],
    queryFn: async () => {
      const response = await api.get<Envelope<AdminUserRow[]>>("/admin/users/", {
        params: { role, q: applied || undefined, page_size: 50 },
      });
      return response.data.data;
    },
  });

  const createUser = useMutation({
    mutationFn: async () => {
      await api.post("/admin/users/", {
        full_name: newUser.full_name.trim(),
        email: newUser.email.trim(),
        phone: newUser.phone.trim() || undefined,
        role: newUser.role,
        password: newUser.password,
      });
    },
    onSuccess: async () => {
      setError(null);
      toast.success(`User ${newUser.email.trim()} created.`);
      setNewUser({ full_name: "", email: "", phone: "", role: "CUSTOMER", password: "" });
      setFormOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const resendVerification = useMutation({
    mutationFn: async (user: AdminUserRow) => {
      const response = await api.post<Envelope<AdminUserRow>>(
        `/admin/users/${user.id}/send-verification/`,
      );
      return response.data.message;
    },
    onSuccess: async (message) => {
      setError(null);
      toast.success(message);
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  const setActive = useMutation({
    mutationFn: async ({ user, active }: { user: AdminUserRow; active: boolean }) => {
      await api.post(`/admin/users/${user.id}/${active ? "activate" : "suspend"}/`);
    },
    onSuccess: async () => {
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="space-y-4">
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

      {!role ? (
        <div className="surface-card p-4">
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm font-medium text-brown">Add a user</p>
            <Button variant="ghost" onClick={() => setFormOpen((open) => !open)}>
              {formOpen ? "Close" : "Add user"}
            </Button>
          </div>
          {formOpen ? (
            <form
              className="mt-3 grid gap-3 md:grid-cols-5"
              onSubmit={(event) => {
                event.preventDefault();
                createUser.mutate();
              }}
            >
              <label className="text-sm">
                <span className="block text-warm-grey">Full name</span>
                <input
                  required
                  value={newUser.full_name}
                  onChange={(event) =>
                    setNewUser({ ...newUser, full_name: event.target.value })
                  }
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="text-sm">
                <span className="block text-warm-grey">Email</span>
                <input
                  required
                  type="email"
                  value={newUser.email}
                  onChange={(event) => setNewUser({ ...newUser, email: event.target.value })}
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="text-sm">
                <span className="block text-warm-grey">Phone</span>
                <input
                  value={newUser.phone}
                  onChange={(event) => setNewUser({ ...newUser, phone: event.target.value })}
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="text-sm">
                <span className="block text-warm-grey">Role</span>
                <select
                  value={newUser.role}
                  onChange={(event) => setNewUser({ ...newUser, role: event.target.value })}
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                >
                  <option value="CUSTOMER">Customer</option>
                  <option value="ASTROLOGER">Astrologer</option>
                  <option value="SUPER_ADMIN">Super Admin</option>
                </select>
              </label>
              <label className="text-sm">
                <span className="block text-warm-grey">Temporary password</span>
                <input
                  required
                  type="password"
                  minLength={8}
                  value={newUser.password}
                  onChange={(event) => setNewUser({ ...newUser, password: event.target.value })}
                  className="mt-1 w-full rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <div className="md:col-span-5">
                <Button type="submit" disabled={createUser.isPending}>
                  Create user
                </Button>
              </div>
            </form>
          ) : null}
        </div>
      ) : null}

      {error ? (
        <p role="alert" className="text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {users.isPending ? <LoadingState label="Loading accounts…" /> : null}
      {users.isError ? (
        <ErrorState message="Accounts could not be loaded." onRetry={() => users.refetch()} />
      ) : null}
      {users.data && users.data.length === 0 ? (
        <div className="surface-card p-6 text-sm text-warm-grey">No accounts found.</div>
      ) : null}

      {users.data && users.data.length > 0 ? (
        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-cream text-left text-xs uppercase tracking-wide text-warm-grey">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Joined</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-soft-beige">
              {users.data.map((user) => (
                <tr key={user.id}>
                  <td className="px-4 py-3">{user.full_name}</td>
                  <td className="px-4 py-3 text-warm-grey">{user.email}</td>
                  <td className="px-4 py-3">{ROLE_LABELS[user.role]}</td>
                  <td className="px-4 py-3">
                    {user.is_active ? "Active" : "Suspended"}
                    <span className="block text-xs text-warm-grey">
                      {user.is_email_verified ? "Email verified" : "Email not verified"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-warm-grey">
                    {new Date(user.created_at).toLocaleDateString("en-IN", {
                      dateStyle: "medium",
                    })}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {!user.is_email_verified ? (
                      <Button
                        variant="ghost"
                        className="mr-2"
                        disabled={resendVerification.isPending}
                        onClick={() => resendVerification.mutate(user)}
                      >
                        Send verification email
                      </Button>
                    ) : null}
                    <Button
                      variant="ghost"
                      disabled={setActive.isPending}
                      onClick={() =>
                        setActive.mutate({ user, active: !user.is_active })
                      }
                    >
                      {user.is_active ? "Suspend" : "Activate"}
                    </Button>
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
