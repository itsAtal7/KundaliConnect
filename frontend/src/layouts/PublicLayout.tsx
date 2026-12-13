import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { MessagesMenu } from "@/components/common/MessagesMenu";
import { NotificationsMenu } from "@/components/common/NotificationsMenu";
import { WhatsAppFloat } from "@/components/common/WhatsAppFloat";
import { api, type Envelope, type PublicSettings } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useI18n, type TranslationKey } from "@/lib/i18n";
import { homePathForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";
import { useCartStore } from "@/store/cart";

interface NavItem {
  labelKey: TranslationKey;
  to: string;
}

const NAV: NavItem[] = [
  { labelKey: "nav.home", to: "/" },
  { labelKey: "nav.about", to: "/about" },
  { labelKey: "nav.panchang", to: "/daily-panchang" },
  { labelKey: "nav.consultation", to: "/astrologers" },
  { labelKey: "nav.pooja", to: "/pooja" },
  { labelKey: "nav.shop", to: "/shop" },
  { labelKey: "nav.ujjain", to: "/ujjain-specials" },
  { labelKey: "nav.remedies", to: "/remedies" },
  { labelKey: "nav.faq", to: "/faq" },
  { labelKey: "nav.blogs", to: "/blogs" },
  { labelKey: "nav.contact", to: "/contact" },
];

const FOOTER_LINKS: NavItem[] = [
  { labelKey: "nav.home", to: "/" },
  { labelKey: "nav.about", to: "/about" },
  { labelKey: "nav.panchang", to: "/daily-panchang" },
  { labelKey: "footer.consultations", to: "/astrologers" },
  { labelKey: "nav.pooja", to: "/pooja" },
  { labelKey: "nav.shop", to: "/shop" },
  { labelKey: "nav.ujjain", to: "/ujjain-specials" },
  { labelKey: "nav.remedies", to: "/remedies" },
  { labelKey: "nav.faq", to: "/faq" },
  { labelKey: "nav.blogs", to: "/blogs" },
  { labelKey: "nav.contact", to: "/contact" },
];

const POLICIES = [
  { labelKey: "footer.privacy" as const, to: "/legal/privacy-policy" },
  { labelKey: "footer.terms" as const, to: "/legal/terms" },
  { labelKey: "footer.shipping" as const, to: "/legal/shipping-policy" },
  { labelKey: "footer.refunds" as const, to: "/legal/cancellation-refund" },
  { labelKey: "footer.consultation" as const, to: "/legal/consultation-policy" },
  { labelKey: "footer.disclaimerLink" as const, to: "/legal/disclaimer" },
];

const FALLBACK_SUPPORT = {
  site_name: "Kundali Connect",
  support_email: "support@ujjain-astro.com",
  support_phone: "+91 98765 43210",
  whatsapp_number: "+919876543210",
  address: "Mahakal Marg, Near Ram Ghat, Ujjain, Madhya Pradesh — 456001",
};

export function PublicLayout() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { t } = useI18n();
  const { user, logout, bootstrapped } = useAuthStore();
  const { cart, token, fetchCart, merge } = useCartStore();
  const location = useLocation();
  const isCheckout =
    /^\/(book|bookings|pooja-bookings|checkout)\//.test(location.pathname) ||
    location.pathname === "/checkout" ||
    /^\/pooja\/[^/]+\/book/.test(location.pathname);

  useEffect(() => {
    void fetchCart();
  }, [fetchCart]);

  useEffect(() => {
    if (user && token) void merge();
  }, [user, token, merge]);

  const unread = useQuery({
    queryKey: ["unread-count"],
    queryFn: async () => {
      const response = await api.get<Envelope<{ unread: number }>>(
        "/notifications/unread-count/",
      );
      return response.data.data.unread;
    },
    enabled: Boolean(user),
    staleTime: 60_000,
  });
  const unreadCount = unread.data ?? 0;

  const settings = useQuery({
    queryKey: ["public-settings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PublicSettings>>("/settings/public/");
      return response.data.data;
    },
    staleTime: 5 * 60_000,
    retry: 0,
  });

  const support = settings.data ?? FALLBACK_SUPPORT;
  const siteName = support.site_name || "Kundali Connect";
  // Only guests and customers book consultations. Staff and astrologers do not.
  const canBook = !user || user.role === "CUSTOMER";
  const isStaff = user?.role === "SUPER_ADMIN" || user?.role === "ASTROLOGER";
  const dashboardPath = homePathForRole(user?.role);

  // Wait for the saved login before we pick header links.
  if (!bootstrapped) {
    return <div className="min-h-screen bg-ivory" />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-ivory text-brown">
      {/* Top Utility Bar */}
      <div className="bg-maroon text-ivory">
        <div className="container-page flex flex-wrap items-center justify-between gap-2 py-1.5 text-[11px] tracking-wide">
          <p>{t("shell.authentic")}</p>
          <div className="flex items-center gap-4 text-soft-beige">
            <span className="hidden sm:inline">{t("shell.languages")}</span>
            <span className="hidden sm:inline">·</span>
            <Link to="/contact" className="hover:text-white">
              {t("shell.help")}
            </Link>
            <LanguageSwitcher tone="dark" />
          </div>
        </div>
      </div>

      {/* Main Header */}
      <header className="sticky top-0 z-40 border-b border-soft-beige bg-cream/95 shadow-2xs backdrop-blur-xs">
        <div className="container-page flex items-center justify-between py-4">
          <Link to="/" className="flex items-center gap-2">
            <img
              src="/kundali-connect-logo.jpeg"
              alt=""
              className="h-12 w-12 rounded-full object-contain"
            />
            <span className="font-serif text-xl font-semibold tracking-wide text-maroon sm:text-2xl">
              {siteName}
            </span>
            <span className="hidden text-xs uppercase tracking-[0.2em] text-warm-grey 2xl:inline">
              {t("shell.tagline")}
            </span>
          </Link>

          {/* Action CTAs & Mobile Toggle */}
          <div className="flex items-center gap-3 text-sm">
            {user ? (
              <>
                <Link
                  to={dashboardPath}
                  className="hidden text-xs text-warm-grey hover:text-burgundy md:inline"
                >
                  {t("shell.dashboard")}
                </Link>
                <div className="hidden md:block">
                  <MessagesMenu />
                </div>
                <div className="hidden md:block">
                  <NotificationsMenu path="/notifications" />
                </div>
                <span className="hidden text-xs text-warm-grey lg:inline">{user.full_name}</span>
                <button
                  onClick={() => void logout()}
                  className="hidden text-xs text-warm-grey hover:text-burgundy md:inline"
                >
                  {t("shell.logout")}
                </button>
              </>
            ) : (
              <Link to="/login" className="hidden text-xs text-warm-grey hover:text-burgundy md:inline">
                {t("shell.login")}
              </Link>
            )}

            {isStaff ? null : (
              <Link
                to="/cart"
                className="relative hidden text-xs text-warm-grey hover:text-burgundy md:inline"
              >
                {t("shell.cart")}
                {cart && cart.item_count > 0 ? (
                  <span className="ml-1 rounded-full bg-burgundy px-1.5 py-0.5 text-[10px] text-ivory">
                    {cart.item_count}
                  </span>
                ) : null}
              </Link>
            )}

            {canBook ? (
              <Link
                to="/astrologers"
                className="hidden rounded-md bg-burgundy px-4 py-2 font-medium text-ivory shadow-2xs transition-colors hover:bg-maroon md:inline-flex"
              >
                {t("shell.book")}
              </Link>
            ) : null}

            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="p-2 text-brown hover:text-burgundy md:hidden"
              aria-label={t("shell.toggleMenu")}
              aria-expanded={mobileMenuOpen}
            >
              <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                {mobileMenuOpen ? (
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M6 18L18 6M6 6l12 12"
                  />
                ) : (
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 6h16M4 12h16M4 18h16"
                  />
                )}
              </svg>
            </button>
          </div>
        </div>

        {/* Desktop Navigation — public pages open to every role */}
        <nav
          aria-label="Primary Navigation"
          className="hidden border-t border-soft-beige/50 bg-cream md:block"
        >
          <div className="container-page">
            <ul className="flex items-center gap-x-6 py-2.5 text-sm font-medium">
              {NAV.map((item) => (
                <li key={item.labelKey}>
                  <NavLink
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) =>
                      cn(
                        "border-b-2 pb-1 transition-colors",
                        isActive
                          ? "border-gold font-semibold text-burgundy"
                          : "border-transparent text-brown hover:text-burgundy",
                      )
                    }
                  >
                    {t(item.labelKey)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        </nav>

        {/* Mobile Navigation Drawer */}
        {mobileMenuOpen && (
          <div className="animate-fadeIn border-t border-soft-beige bg-cream px-4 py-4 shadow-lg md:hidden">
            <ul className="space-y-3 text-base">
              {NAV.map((item) => (
                <li key={item.labelKey}>
                  <NavLink
                    to={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "block py-1 font-medium transition-colors",
                        isActive
                          ? "font-semibold text-burgundy"
                          : "text-brown hover:text-burgundy",
                      )
                    }
                  >
                    {t(item.labelKey)}
                  </NavLink>
                </li>
              ))}
            </ul>
            <div className="mt-4 space-y-2 border-t border-soft-beige pt-4">
              {user ? (
                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <Link to={dashboardPath} onClick={() => setMobileMenuOpen(false)} className="text-burgundy underline">
                    {t("shell.dashboard")}
                  </Link>
                  <Link to="/messages" onClick={() => setMobileMenuOpen(false)} className="text-burgundy underline">
                    {t("shell.messages")}
                  </Link>
                  <Link to="/notifications" onClick={() => setMobileMenuOpen(false)} className="text-burgundy underline">
                    {t("shell.alerts")}{unreadCount > 0 ? ` (${unreadCount})` : ""}
                  </Link>
                </div>
              ) : null}
              {canBook ? (
                <Link
                  to="/astrologers"
                  onClick={() => setMobileMenuOpen(false)}
                  className="block rounded-md bg-burgundy py-2.5 text-center font-medium text-ivory"
                >
                  {t("shell.book")}
                </Link>
              ) : null}
              {user ? (
                <button
                  onClick={() => {
                    setMobileMenuOpen(false);
                    void logout();
                  }}
                  className="block w-full py-1 text-center text-sm text-warm-grey"
                >
                  {t("shell.logout")} ({user.full_name})
                </button>
              ) : (
                <Link
                  to="/login"
                  onClick={() => setMobileMenuOpen(false)}
                  className="block py-1 text-center text-sm text-warm-grey"
                >
                  {t("shell.login")}
                </Link>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Page Content */}
      <main className="flex-1">
        <Outlet />
      </main>

      {/* Persistent Floating WhatsApp — hidden on checkout/payment pages */}
      {isCheckout ? null : <WhatsAppFloat phoneNumber={support.whatsapp_number} />}

      {/* Footer */}
      <footer className="mt-16 bg-burgundy text-ivory">
        <div className="container-page grid gap-8 py-12 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <img
              src="/kundali-connect-logo.jpeg"
              alt=""
              className="h-24 w-24 rounded-full bg-ivory object-contain"
            />
            <p className="mt-3 text-sm leading-relaxed text-soft-beige">
              {t("footer.tagline")}
            </p>
          </div>

          <div>
            <h2 className="font-serif text-lg font-semibold text-ivory">{t("footer.quickLinks")}</h2>
            <ul className="mt-3 space-y-2 text-sm text-soft-beige">
              {FOOTER_LINKS.map((link) => (
                <li key={link.labelKey}>
                  <Link to={link.to} className="transition-colors hover:text-gold">
                    {t(link.labelKey)}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h2 className="font-serif text-lg font-semibold text-ivory">{t("footer.policies")}</h2>
            <ul className="mt-3 space-y-2 text-sm text-soft-beige">
              {POLICIES.map((policy) => (
                <li key={policy.labelKey}>
                  <Link to={policy.to} className="transition-colors hover:text-gold">
                    {t(policy.labelKey)}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h2 className="font-serif text-lg font-semibold text-ivory">{t("footer.office")}</h2>
            <p className="mt-3 text-sm leading-relaxed text-soft-beige">
              {support.address}
              <span className="mt-2 block">{t("footer.email")}: {support.support_email}</span>
              <span>{t("footer.whatsapp")}: {support.whatsapp_number}</span>
            </p>
          </div>
        </div>

        <div className="border-t border-ivory/20 bg-maroon py-4 text-center text-xs text-soft-beige">
          <div className="container-page space-y-2">
            <p>
              <strong>{t("footer.disclaimerLink")}:</strong> {t("footer.disclaimer")}
            </p>
            <p>© {new Date().getFullYear()} {siteName}. {t("footer.rights")}</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
