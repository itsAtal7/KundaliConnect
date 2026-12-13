import { AdminUsersTable } from "@/pages/admin/AdminUsersTable";

export function AdminUsersPage() {
  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Users</p>
        <h1 className="mt-2 font-serif text-3xl">Platform users</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Every account, its role and its access state.
        </p>
      </header>
      <AdminUsersTable />
    </div>
  );
}
