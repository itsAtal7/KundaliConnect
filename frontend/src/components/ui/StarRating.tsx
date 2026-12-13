import { useState } from "react";

import { cn } from "@/lib/cn";

interface StarRatingProps {
  value: number;
  onChange?: (rating: number) => void;
  name?: string;
  readOnly?: boolean;
}

/** Accessible 1–5 star picker built on radio inputs. Value 0 means no rating yet. */
export function StarRating({
  value,
  onChange,
  name = "rating",
  readOnly = false,
}: StarRatingProps) {
  const [hovered, setHovered] = useState(0);
  const active = hovered || value;

  return (
    <div
      role="radiogroup"
      aria-label="Rating"
      className="flex items-center gap-1"
      onMouseLeave={() => setHovered(0)}
    >
      {[1, 2, 3, 4, 5].map((rating) => (
        <label
          key={rating}
          className={cn(
            "rounded-sm p-0.5 focus-within:ring-2 focus-within:ring-burgundy/40",
            readOnly ? "cursor-default" : "cursor-pointer",
          )}
          onMouseEnter={() => (readOnly ? undefined : setHovered(rating))}
        >
          <input
            type="radio"
            name={name}
            value={rating}
            checked={value === rating}
            disabled={readOnly}
            onChange={() => onChange?.(rating)}
            className="sr-only"
          />
          <span
            aria-hidden
            className={cn(
              "text-2xl leading-none transition-colors",
              rating <= active ? "text-gold" : "text-gold/30",
            )}
          >
            ★
          </span>
          <span className="sr-only">
            {rating} {rating === 1 ? "star" : "stars"}
          </span>
        </label>
      ))}
      {value > 0 ? <span className="ml-2 text-sm text-warm-grey">{value} / 5</span> : null}
    </div>
  );
}
