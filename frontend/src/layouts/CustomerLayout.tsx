import { DashboardShell, type PortalNavItem } from "@/layouts/DashboardShell";

const NAV: PortalNavItem[] = [
  { labelKey: "portal.dashboard", to: "/dashboard", end: true },
  { labelKey: "portal.orders", to: "/orders", end: true },
  { labelKey: "portal.appointments", to: "/appointments" },
  { labelKey: "portal.consultations", to: "/consultations" },
  { labelKey: "portal.poojaBookings", to: "/pooja-bookings" },
  { labelKey: "portal.notifications", to: "/notifications" },
  { labelKey: "portal.profile", to: "/profile" },
  { labelKey: "portal.settings", to: "/settings" },
];

export function CustomerLayout() {
  return <DashboardShell portalKey="portal.customer" navItems={NAV} />;
}
