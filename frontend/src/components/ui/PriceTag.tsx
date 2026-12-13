import { formatINR } from "@/lib/format";

interface PriceTagProps {
  price: string;
  discountPrice: string | null;
  effectivePrice: string;
  size?: "sm" | "lg";
}

export function PriceTag({ price, discountPrice, effectivePrice, size = "sm" }: PriceTagProps) {
  const hasDiscount =
    discountPrice !== null && Number(discountPrice) < Number(price);
  return (
    <div className="flex flex-wrap items-baseline gap-2">
      {hasDiscount ? (
        <span className="text-[10px] font-medium uppercase tracking-wide text-warm-grey">
          Sale price
        </span>
      ) : null}
      <span
        className={size === "lg" ? "font-serif text-2xl text-maroon" : "font-serif text-lg text-maroon"}
        aria-label={hasDiscount ? "Sale price" : "Price"}
      >
        {formatINR(effectivePrice)}
      </span>
      {hasDiscount ? (
        <span className="text-sm text-warm-grey line-through" aria-label="Regular price">
          {formatINR(price)}
        </span>
      ) : null}
    </div>
  );
}
