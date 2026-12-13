import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";

type Variant = "primary" | "gold" | "ghost";

const base =
  "inline-flex items-center justify-center gap-2 rounded-md px-5 py-2.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50";

const variants: Record<Variant, string> = {
  primary: "bg-burgundy text-ivory hover:bg-maroon",
  gold: "bg-gold text-maroon hover:bg-soft-beige",
  ghost: "border border-gold/60 text-maroon hover:bg-cream",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

export function Button({ variant = "primary", className, ...props }: ButtonProps) {
  return <button className={cn(base, variants[variant], className)} {...props} />;
}

interface ButtonLinkProps {
  to: string;
  variant?: Variant;
  className?: string;
  children: ReactNode;
}

export function ButtonLink({ to, variant = "primary", className, children }: ButtonLinkProps) {
  return (
    <Link to={to} className={cn(base, variants[variant], className)}>
      {children}
    </Link>
  );
}
