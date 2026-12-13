import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

type Tone = "gold" | "burgundy" | "muted" | "success" | "danger";

const tones: Record<Tone, string> = {
  gold: "bg-cream text-maroon border-gold/50",
  burgundy: "bg-burgundy text-ivory border-burgundy",
  muted: "bg-white text-warm-grey border-soft-beige",
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  danger: "bg-red-50 text-red-800 border-red-200",
};

interface BadgeProps {
  tone?: Tone;
  className?: string;
  children: ReactNode;
}

export function Badge({ tone = "gold", className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
