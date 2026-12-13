import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { apiErrorMessage } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useAuthStore } from "@/store/auth";

export function RegisterPage() {
  const { t } = useI18n();
  const register = useAuthStore((state) => state.register);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({
        full_name: form.full_name,
        email: form.email,
        phone: form.phone || undefined,
        password: form.password,
      });
      setSubmitted(true);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <div className="container-page flex justify-center py-16">
        <div className="surface-card w-full max-w-md p-8 text-center">
          <h1 className="font-serif text-3xl text-maroon">{t("auth.checkEmail")}</h1>
          <p className="mt-3 text-sm text-brown/80">
            {t("auth.checkEmailCopy")} <strong>{form.email}</strong>. {t("auth.checkEmailTail")}
          </p>
          <Link
            to="/login"
            className="mt-6 inline-flex text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
          >
            {t("auth.goLogin")}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container-page flex justify-center py-16">
      <div className="w-full max-w-md">
        <header>
          <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("auth.registerBadge")}</p>
          <h1 className="mt-3 font-serif text-3xl">{t("auth.registerTitle")}</h1>
          <p className="mt-2 text-sm text-brown/80">{t("auth.registerCopy")}</p>
        </header>

        <form onSubmit={onSubmit} className="surface-card mt-6 space-y-5 p-6">
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.fullName")}</span>
            <input
              required
              value={form.full_name}
              onChange={(event) => setForm({ ...form, full_name: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.email")}</span>
            <input
              required
              type="email"
              autoComplete="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.whatsapp")}</span>
            <input
              value={form.phone}
              onChange={(event) => setForm({ ...form, phone: event.target.value })}
              placeholder="+91…"
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
          </label>

          <label className="flex flex-col gap-1 text-sm">
            <span className="text-warm-grey">{t("auth.password")}</span>
            <input
              required
              type="password"
              minLength={8}
              autoComplete="new-password"
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
              className="rounded-md border border-soft-beige bg-white px-3 py-2"
            />
            <span className="text-xs text-warm-grey">{t("auth.minPassword")}</span>
          </label>

          {error ? (
            <p role="alert" className="text-sm text-burgundy">
              {error}
            </p>
          ) : null}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? t("auth.creating") : t("auth.createAccount")}
          </Button>

          <p className="text-center text-sm text-warm-grey">
            {t("auth.already")}{" "}
            <Link to="/login" className="text-burgundy underline">
              {t("auth.login")}
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
