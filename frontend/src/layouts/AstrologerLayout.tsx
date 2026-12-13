import { DashboardShell, type PortalNavItem } from "@/layouts/DashboardShell";

const NAV: PortalNavItem[] = [
  { labelKey: "portal.dashboard", to: "/astrologer/dashboard", end: true },
  { labelKey: "portal.products", to: "/astrologer/products" },
  { labelKey: "portal.orders", to: "/astrologer/orders" },
  { labelKey: "portal.pooja", to: "/astrologer/pooja" },
  { labelKey: "portal.poojaBookings", to: "/astrologer/pooja-bookings" },
  { labelKey: "portal.consultations", to: "/astrologer/consultations" },
  { labelKey: "portal.consultationRequests", to: "/astrologer/consultation" },
  { labelKey: "portal.appointments", to: "/astrologer/appointments" },
  { labelKey: "portal.availability", to: "/astrologer/availability" },
  { labelKey: "portal.earnings", to: "/astrologer/earnings" },
  { labelKey: "portal.reviews", to: "/astrologer/reviews" },
  { labelKey: "portal.profile", to: "/astrologer/profile" },
  { labelKey: "portal.settings", to: "/astrologer/settings" },
];

export function AstrologerLayout() {
  return <DashboardShell portalKey="portal.astrologer" navItems={NAV} />;
}
