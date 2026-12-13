import { useMemo, useState } from "react";

import type { PanchangCityOption } from "@/lib/panchang";
import { useI18n } from "@/lib/i18n";

export function CitySelector({
  cities,
  value,
  onChange,
}: {
  cities: PanchangCityOption[];
  value: string;
  onChange: (slug: string) => void;
}) {
  const { t } = useI18n();
  const [query, setQuery] = useState("");

  const grouped = useMemo(() => {
    const filtered = cities.filter((city) =>
      `${city.name} ${city.state}`.toLowerCase().includes(query.trim().toLowerCase()),
    );
    const map = new Map<string, PanchangCityOption[]>();
    for (const city of filtered) {
      const list = map.get(city.state) ?? [];
      list.push(city);
      map.set(city.state, list);
    }
    return [...map.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }, [cities, query]);

  return (
    <div className="flex flex-col gap-2">
      <label htmlFor="panchang-city-search" className="text-xs uppercase tracking-wide text-warm-grey">
        {t("panchang.city")}
      </label>
      <input
        id="panchang-city-search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder={t("panchang.citySearch")}
        className="w-full rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
        autoComplete="off"
      />
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-md border border-soft-beige bg-white px-3 py-2 text-sm"
        aria-label={t("panchang.city")}
        size={1}
      >
        {grouped.length === 0 ? <option value={value}>{t("panchang.noCity")}</option> : null}
        {grouped.map(([state, list]) => (
          <optgroup key={state} label={state}>
            {list.map((city) => (
              <option key={city.slug} value={city.slug}>
                {city.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}
