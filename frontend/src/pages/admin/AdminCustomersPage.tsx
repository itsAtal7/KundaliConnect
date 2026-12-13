import { AdminUsersTable } from "@/pages/admin/AdminUsersTable";

export function AdminCustomersPage() {
  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Customers</p>
        <h1 className="mt-2 font-serif text-3xl">Customers</h1>
        <p className="mt-1 text-sm text-warm-grey">
          Customer accounts and their access state.
        </p>
      </header>
      <AdminUsersTable role="CUSTOMER" />
    </div>
  );
}
