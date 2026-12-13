import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { api, apiErrorMessage, type Envelope, type PublicSettings } from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";

const PURPOSES: { value: string; labelKey: TranslationKey }[] = [
  { value: "KUNDALI_CONSULTATION", labelKey: "contact.pKundali" },
  { value: "POOJA_ANUSHTHAN", labelKey: "contact.pPooja" },
  { value: "PRODUCT_ENQUIRY", labelKey: "contact.pProduct" },
  { value: "ORDER_SUPPORT", labelKey: "contact.pOrder" },
  { value: "GENERAL", labelKey: "contact.pGeneral" },
];

interface FormState {
  name: string;
  phone: string;
  email: string;
  purpose: string;
  message: string;
  website: string;
}

export function ContactPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const defaultPurpose = params.get("purpose") ?? "GENERAL";
  const [form, setForm] = useState<FormState>({
    name: "",
    phone: "",
    email: "",
    purpose: PURPOSES.some((item) => item.value === defaultPurpose)
      ? defaultPurpose
      : "GENERAL",
    message: "",
    website: "",
  });

  const settings = useQuery({
    queryKey: ["public-settings"],
    queryFn: async () => {
      const response = await api.get<Envelope<PublicSettings>>("/settings/public/");
      return response.data.data;
    },
  });

  const submit = useMutation({
    mutationFn: async () => {
      await api.post("/contact-enquiries/", form);
    },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    submit.mutate();
  }

  const support = settings.data;

  return (
    <div className="container-page py-12">
      <header className="max-w-2xl">
        <p className="text-xs uppercase tracking-[0.25em] text-gold">{t("contact.badge")}</p>
        <h1 className="mt-3 font-serif text-4xl">{t("contact.title")}</h1>
        <p className="mt-3 text-sm text-brown/80">{t("contact.intro")}</p>
      </header>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1.3fr_1fr]">
        <section className="surface-card p-6 sm:p-8">
          {submit.isSuccess ? (
            <div role="status" className="py-8 text-center">
              <p className="font-serif text-2xl text-maroon">{t("contact.successTitle")}</p>
              <p className="mt-3 text-sm text-brown/80">{t("contact.successCopy")}</p>
              <Button
                variant="ghost"
                className="mt-6"
                onClick={() => {
                  setForm({
                    name: "",
                    phone: "",
                    email: "",
                    purpose: "GENERAL",
                    message: "",
                    website: "",
                  });
                  submit.reset();
                }}
              >
                {t("contact.sendAnother")}
              </Button>
            </div>
          ) : (
            <form onSubmit={onSubmit} className="space-y-5">
              <div className="grid gap-5 sm:grid-cols-2">
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">{t("contact.name")}</span>
                  <input
                    required
                    value={form.name}
                    onChange={(event) => setForm({ ...form, name: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">{t("contact.phone")}</span>
                  <input
                    required
                    value={form.phone}
                    onChange={(event) => setForm({ ...form, phone: event.target.value })}
                    placeholder="+91…"
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
              </div>

              <div className="grid gap-5 sm:grid-cols-2">
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">{t("contact.email")}</span>
                  <input
                    required
                    type="email"
                    value={form.email}
                    onChange={(event) => setForm({ ...form, email: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  />
                </label>
                <label className="flex flex-col gap-1 text-sm">
                  <span className="text-warm-grey">{t("contact.purpose")}</span>
                  <select
                    value={form.purpose}
                    onChange={(event) => setForm({ ...form, purpose: event.target.value })}
                    className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  >
                    {PURPOSES.map((purpose) => (
                      <option key={purpose.value} value={purpose.value}>
                        {t(purpose.labelKey)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">{t("contact.message")}</span>
                <textarea
                  required
                  rows={6}
                  value={form.message}
                  onChange={(event) => setForm({ ...form, message: event.target.value })}
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                  placeholder={t("contact.messagePlaceholder")}
                />
              </label>

              <label className="hidden" aria-hidden="true">
                Website
                <input
                  tabIndex={-1}
                  autoComplete="off"
                  value={form.website}
                  onChange={(event) => setForm({ ...form, website: event.target.value })}
                />
              </label>

              {submit.isError ? (
                <p role="alert" className="text-sm text-burgundy">
                  {apiErrorMessage(submit.error)}
                </p>
              ) : null}

              <Button type="submit" disabled={submit.isPending}>
                {submit.isPending ? t("contact.sending") : t("contact.send")}
              </Button>
            </form>
          )}
        </section>

        <aside className="space-y-4">
          <div className="surface-card p-6">
            <h2 className="font-serif text-xl">{t("contact.office")}</h2>
            <p className="mt-3 text-sm leading-relaxed text-brown/80">
              {support?.address ?? "Mahakal Marg, Near Ram Ghat, Ujjain, Madhya Pradesh — 456001"}
            </p>
            <dl className="mt-4 space-y-2 text-sm text-brown/80">
              <div>
                <dt className="inline text-warm-grey">{t("contact.email")}: </dt>
                <dd className="inline">{support?.support_email ?? "support@ujjain-astro.com"}</dd>
              </div>
              <div>
                <dt className="inline text-warm-grey">{t("contact.phoneLabel")}: </dt>
                <dd className="inline">{support?.support_phone ?? "+91 98765 43210"}</dd>
              </div>
              <div>
                <dt className="inline text-warm-grey">{t("footer.whatsapp")}: </dt>
                <dd className="inline">{support?.whatsapp_number ?? "+91 98765 43210"}</dd>
              </div>
            </dl>
          </div>
          <div className="rounded-lg border border-gold/40 bg-cream p-6 text-sm text-brown/80">
            <p className="font-serif text-lg text-maroon">{t("contact.privacyTitle")}</p>
            <p className="mt-2">{t("contact.privacyCopy")}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
