import { ButtonLink } from "@/components/ui/Button";
import { useI18n } from "@/lib/i18n";

export function NotFoundPage() {
  const { t } = useI18n();

  return (
    <div className="container-page py-20 text-center">
      <p className="font-serif text-6xl text-gold">404</p>
      <h1 className="mt-4 font-serif text-3xl">{t("notfound.title")}</h1>
      <p className="mt-3 text-sm text-warm-grey">{t("notfound.copy")}</p>
      <ButtonLink to="/shop" className="mt-6">
        {t("cart.goShop")}
      </ButtonLink>
    </div>
  );
}
