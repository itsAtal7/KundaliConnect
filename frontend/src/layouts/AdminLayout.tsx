import { DashboardShell, type PortalNavItem } from "@/layouts/DashboardShell";

const NAV: PortalNavItem[] = [
  { labelKey: "portal.dashboard", to: "/admin/dashboard", end: true },
  { labelKey: "portal.customers", to: "/admin/customers" },
  { labelKey: "portal.astrologers", to: "/admin/astrologers" },
  { labelKey: "portal.products", to: "/admin/products" },
  { labelKey: "portal.pooja", to: "/admin/pooja" },
  { labelKey: "portal.poojaBookings", to: "/admin/pooja-bookings" },
  { labelKey: "portal.orders", to: "/admin/orders" },
  { labelKey: "portal.consultations", to: "/admin/consultations" },
  { labelKey: "portal.reviews", to: "/admin/reviews" },
  { labelKey: "portal.refunds", to: "/admin/refunds" },
  { labelKey: "portal.content", to: "/admin/content" },
  { labelKey: "portal.messages", to: "/admin/messages" },
  { labelKey: "portal.users", to: "/admin/users" },
  { labelKey: "portal.settings", to: "/admin/settings" },
];

export function AdminLayout() {
  return <DashboardShell portalKey="portal.admin" navItems={NAV} />;
}
