import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { apiErrorMessage } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { homePathForRole } from "@/lib/roles";
import { useAuthStore } from "@/store/auth";

export function LoginPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { user, login } = useAuthStore();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const requested = params.get("next");

  if (user) {
    return <Navigate to={requested || homePathForRole(user.role)} replace />;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      const role = useAuthStore.getState().user?.role;
      navigate(requested || homePathForRole(role), { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="container-page flex justify-center py-16">
      <div className="w-full max-w-md">
        <header>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("auth.account")}</p>
          <h1 className="mt-3 font-serif text-3xl">{t("auth.login")}</h1>
          <p className="mt-2 text-sm text-brown/80">{t("auth.loginCopy")}</p>
        </header>

        <form onSubmit={onSubmit} className="surface-card mt-6 space-y-5 p-6">
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.email")}</span>
            <input
              required
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.password")}</span>
            <input
              required
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          {error ? (
            <p role="alert" className="text-sm text-burgundy">
              {error}
            </p>
          ) : null}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? t("auth.loggingIn") : t("auth.login")}
          </Button>

          <p className="text-center text-sm text-warm-grey">
            {t("auth.newHere")}{" "}
            <Link to="/register" className="text-burgundy underline">
              {t("auth.createAccount")}
            </Link>
          </p>
        </form>

        <p className="mt-4 text-center text-xs text-warm-grey">{t("auth.verifyNote")}</p>
      </div>
    </div>
  );
}
