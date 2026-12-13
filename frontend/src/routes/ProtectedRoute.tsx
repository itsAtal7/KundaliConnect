import { Navigate, Outlet, useLocation } from "react-router-dom";

import { LoadingState } from "@/components/ui/States";
import type { Role } from "@/lib/api";
import { homePathForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

/**
 * Server-checked session guard. The role comes from `/auth/me/`, never from the URL.
 * A signed-in user who opens another portal is sent to their own home route.
 */
export function ProtectedRoute({ allow }: { allow: Role[] }) {
  const location = useLocation();
  const { user, status, bootstrapped } = useAuthStore();

  if (!bootstrapped || status === "loading") {
    return (
      <div className="container-page py-16">
        <LoadingState label="Checking your session…" />
      </div>
    );
  }

  if (!user) {
    return (
      <Navigate
        to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`}
        replace
      />
    );
  }

  if (!allow.includes(user.role)) {
    return <Navigate to={homePathForRole(user.role)} replace />;
  }

  return <Outlet />;
}
