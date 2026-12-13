import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { MessagesMenu } from "@/components/common/MessagesMenu";
import { NotificationsMenu } from "@/components/common/NotificationsMenu";
import { cn } from "@/lib/cn";
import { useI18n, type TranslationKey } from "@/lib/i18n";
import { homePathForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

export interface PortalNavItem {
  labelKey: TranslationKey;
  to: string;
  end?: boolean;
}

interface DashboardShellProps {
  portalKey: TranslationKey;
  navItems: PortalNavItem[];
  children?: never;
}

/** Shared header, sidebar and content frame for the three authenticated portals. */
export function DashboardShell({ portalKey, navItems }: DashboardShellProps) {
  const navigate = useNavigate();
  const { t } = useI18n();
  const portal = t(portalKey);
  const { user, logout } = useAuthStore();
  const [menuOpen, setMenuOpen] = useState(false);
  const home = homePathForRole(user?.role);
  const notificationsPath =
    user?.role === "SUPER_ADMIN"
      ? "/admin/notifications"
      : user?.role === "ASTROLOGER"
        ? "/astrologer/notifications"
        : "/notifications";

  async function onLogout() {
    await logout();
    navigate("/", { replace: true });
  }

  return (
    <div className="min-h-screen bg-ivory text-brown">
      <header className="sticky top-0 z-40 border-b border-soft-beige bg-cream/95 backdrop-blur-xs">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMenuOpen((open) => !open)}
              aria-label={t("shell.toggleMenu")}
              aria-expanded={menuOpen}
              className="rounded-md p-2 text-brown hover:text-burgundy md:hidden"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d={menuOpen ? "M6 18L18 6M6 6l12 12" : "M4 6h16M4 12h16M4 18h16"}
                />
              </svg>
            </button>
            <Link to={home} className="flex items-baseline gap-2">
              <img
                src="/kundali-connect-logo.jpeg"
                alt="Kundali Connect"
                className="h-12 w-12 object-contain"
              />
            </Link>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <NotificationsMenu path={notificationsPath} />
            <MessagesMenu />
            <LanguageSwitcher />
            <span className="hidden text-warm-grey lg:inline">
              {user?.full_name}
              {user
                ? ` · ${t(
                    user.role === "SUPER_ADMIN"
                      ? "portal.admin"
                      : user.role === "ASTROLOGER"
                        ? "portal.astrologer"
                        : "portal.customer",
                  )}`
                : ""}
            </span>
            <button
              type="button"
              onClick={() => void onLogout()}
              className="text-warm-grey hover:text-burgundy"
            >
              {t("shell.logout")}
            </button>
          </div>
        </div>
      </header>

      {menuOpen ? (
        <nav aria-label={`${portal} navigation`} className="border-b border-soft-beige bg-cream px-4 py-3 md:hidden">
          <ul className="space-y-1 text-sm">
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      "block rounded-md px-3 py-2",
                      isActive
                        ? "bg-burgundy text-ivory"
                        : "text-brown hover:bg-cream-dark/40",
                    )
                  }
                >
                  {t(item.labelKey)}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      ) : null}

      <div className="mx-auto flex w-full max-w-7xl gap-6 px-4 py-6 sm:px-6">
        <aside className="hidden w-56 shrink-0 md:block">
          <nav aria-label={`${portal} navigation`}>
            <p className="px-3 text-[11px] uppercase tracking-[0.2em] text-warm-grey">
              {portal} {t("shell.portal")}
            </p>
            <ul className="mt-3 space-y-1 text-sm">
              {navItems.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      cn(
                        "block rounded-md px-3 py-2 transition-colors",
                        isActive
                          ? "bg-burgundy font-medium text-ivory"
                          : "text-brown hover:bg-cream-dark/40",
                      )
                    }
                  >
                    {t(item.labelKey)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <Link
            to="/"
            className="mt-6 block px-3 text-xs text-warm-grey underline hover:text-burgundy"
          >
            {t("shell.backToSite")}
          </Link>
        </aside>

        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
