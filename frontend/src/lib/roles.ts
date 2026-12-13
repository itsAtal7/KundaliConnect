import type { Role } from "@/lib/api";

/** The one place that maps a role to its home route. */
export const ROLE_HOME: Record<Role, string> = {
  SUPER_ADMIN: "/admin/dashboard",
  ASTROLOGER: "/astrologer/dashboard",
  CUSTOMER: "/dashboard",
};

export const ROLE_LABEL: Record<Role, string> = {
  SUPER_ADMIN: "Admin",
  ASTROLOGER: "Astrologer",
  CUSTOMER: "Customer",
};

export function homePathForRole(role: Role | null | undefined): string {
  return role ? ROLE_HOME[role] : "/login";
}
