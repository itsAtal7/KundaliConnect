import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { LoadingState } from "@/components/ui/States";
import { useAuthStore } from "@/store/auth";

export function RequireAuth({ children }: { children: ReactNode }) {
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

  return <>{children}</>;
}
