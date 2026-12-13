import { api, type Envelope } from "@/lib/api";

export interface PanchangTime {
  iso: string;
  time: string;
  next_day: boolean;
  previous_day?: boolean;
  date: string;
}

export interface PanchangRange {
  start: PanchangTime;
  end: PanchangTime;
  duration_minutes: number;
}

export interface PanchangCityOption {
  name: string;
  slug: string;
  state: string;
  state_code?: string;
  country: string;
  latitude: number;
  longitude: number;
  timezone: string;
  is_popular: boolean;
}

export interface PanchangElement {
  number?: number;
  index?: number;
  name: string;
  name_hi: string;
  paksha?: "SHUKLA" | "KRISHNA";
  paksha_name?: string;
  paksha_name_hi?: string;
  pada?: number;
  lord?: string;
  lord_hi?: string;
  start: PanchangTime;
  end: PanchangTime;
  next_name?: string;
  next_name_hi?: string;
}

export interface TimingItem {
  key: string;
  title: string;
  title_hi: string;
  start: PanchangTime;
  end: PanchangTime;
  range: PanchangRange;
  note: string;
  note_hi: string;
}

export interface ChoghadiyaSlot {
  name: string;
  name_hi: string;
  nature: "Auspicious" | "Neutral" | "Inauspicious";
  nature_hi: string;
  planet: string;
  purpose: string;
  auspicious: boolean;
  neutral: boolean;
  start: PanchangTime;
  end: PanchangTime;
}

export interface FestivalOccurrence {
  id: string;
  name: string;
  name_hi: string;
  slug: string;
  description: string;
  description_hi: string;
  date: string;
  is_vrat: boolean;
  type: string;
  timing_basis: string;
  puja_timing: {
    start: string;
    start_time: string;
    end: string;
    end_time: string;
    next_day: boolean;
  } | null;
  regions: string[];
  regional_notes: string;
  is_regional_for_city: boolean;
}

export interface PanchangDay {
  city: PanchangCityOption;
  date: string;
  date_display: string;
  timezone: string;
  ayanamsa: string;
  ayanamsa_value: number;
  month_system: "PURNIMANTA" | "AMANTA";
  sun: {
    sunrise: PanchangTime;
    sunset: PanchangTime;
    moonrise: PanchangTime | null;
    moonset: PanchangTime | null;
    solar_noon: PanchangTime;
    day_duration_minutes: number;
    night_duration_minutes: number;
    next_sunrise: PanchangTime;
  };
  moon: {
    phase: string;
    phase_hi: string;
    phase_index: number;
    illumination_percent: number;
    rashi: { index: number; name: string; name_hi: string; english: string };
    nakshatra: { index: number; name: string; name_hi: string; pada: number; lord: string; lord_hi?: string };
    sun_rashi: { index: number; name: string; name_hi: string; english: string };
  };
  panchang: {
    tithi: PanchangElement;
    nakshatra: PanchangElement;
    yoga: PanchangElement;
    karana: PanchangElement;
    vara: {
      index: number;
      name: string;
      name_hi: string;
      english: string;
      english_hi: string;
      lord: string;
      lord_hi: string;
    };
  };
  hindu_calendar: {
    vikram_samvat: number;
    shaka_samvat: number;
    hindu_month: string;
    hindu_month_hi: string;
    amanta_month: string;
    amanta_month_hi: string;
    purnimanta_month: string;
    purnimanta_month_hi: string;
    paksha: "SHUKLA" | "KRISHNA";
    paksha_name: string;
    paksha_name_hi: string;
    ritu: { name: string; name_hi: string; english: string };
    ayana: { key: string; name: string; name_hi: string };
  };
  panchak: { active: boolean; start: PanchangTime | null; end: PanchangTime | null };
  bhadra: { active: boolean; start: PanchangTime | null; end: PanchangTime | null };
  auspicious: TimingItem[];
  inauspicious: TimingItem[];
  choghadiya: { day: ChoghadiyaSlot[]; night: ChoghadiyaSlot[] };
  festivals: FestivalOccurrence[];
  upcoming_festivals: FestivalOccurrence[];
  generated_at: string;
}

export interface MonthlyDaySummary {
  date: string;
  weekday: string;
  weekday_hi: string;
  tithi: string;
  tithi_hi: string;
  paksha: "SHUKLA" | "KRISHNA";
  nakshatra: string;
  nakshatra_hi: string;
  yoga: string;
  karana: string;
  hindu_month: string;
  hindu_month_hi: string;
  sunrise: string;
  sunset: string;
  festivals: string[];
  is_purnima: boolean;
  is_amavasya: boolean;
}

export interface MonthlyPanchang {
  city: PanchangCityOption;
  year: number;
  month: number;
  ayanamsa: string;
  month_system: string;
  days: MonthlyDaySummary[];
}

export const PANCHANG_CITY_KEY = "ujjain.panchang.city";
export const DEFAULT_CITY = "ujjain";

export function savedCity(): string {
  if (typeof window === "undefined") return DEFAULT_CITY;
  return window.localStorage.getItem(PANCHANG_CITY_KEY) || DEFAULT_CITY;
}

export function rememberCity(slug: string): void {
  if (typeof window !== "undefined") {
    window.localStorage.setItem(PANCHANG_CITY_KEY, slug);
  }
}

export function todayISO(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset();
  return new Date(now.getTime() - offset * 60_000).toISOString().slice(0, 10);
}

export function shiftDate(value: string, days: number): string {
  const date = new Date(`${value}T12:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return `${hours}h ${rest}m`;
}

export async function fetchCities(query = ""): Promise<PanchangCityOption[]> {
  const response = await api.get<Envelope<PanchangCityOption[]>>("/panchang/cities/", {
    params: query ? { q: query } : undefined,
  });
  return response.data.data;
}

export async function fetchDaily(
  city: string,
  date: string,
): Promise<PanchangDay> {
  const response = await api.get<Envelope<PanchangDay>>("/panchang/daily/", {
    params: { city, date },
  });
  return response.data.data;
}

export async function fetchMonthly(
  city: string,
  year: number,
  month: number,
): Promise<MonthlyPanchang> {
  const response = await api.get<Envelope<MonthlyPanchang>>("/panchang/monthly/", {
    params: { city, year, month },
  });
  return response.data.data;
}

export async function fetchFestivals(
  city: string,
  year: number,
  month?: number,
): Promise<{ city: string; year: number; month: number | null; festivals: FestivalOccurrence[] }> {
  const response = await api.get<
    Envelope<{ city: string; year: number; month: number | null; festivals: FestivalOccurrence[] }>
  >("/panchang/festivals/", {
    params: { city, year, month },
  });
  return response.data.data;
}
