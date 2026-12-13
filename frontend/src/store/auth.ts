import { create } from "zustand";

import { api, setAccessToken, type Role } from "@/lib/api";

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  role: Role;
  is_email_verified: boolean;
  avatar_url?: string | null;
}

interface RegisterInput {
  full_name: string;
  email: string;
  phone?: string;
  password: string;
}

interface AuthState {
  user: AuthUser | null;
  status: "idle" | "loading" | "authenticated" | "error";
  bootstrapped: boolean;
  bootstrap: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
}

let bootstrapInFlight: Promise<void> | null = null;

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  status: "idle",
  bootstrapped: false,
  bootstrap: async () => {
    if (get().bootstrapped) return;
    if (bootstrapInFlight) return bootstrapInFlight;
    bootstrapInFlight = (async () => {
      set({ status: "loading" });
      try {
        const refreshed = await api.post("/auth/refresh/");
        setAccessToken(refreshed.data.data.access);
        const me = await api.get("/auth/me/");
        set({ user: me.data.data, status: "authenticated", bootstrapped: true });
      } catch {
        setAccessToken(null);
        set({ user: null, status: "idle", bootstrapped: true });
      }
    })().finally(() => {
      bootstrapInFlight = null;
    });
    return bootstrapInFlight;
  },
  login: async (email, password) => {
    set({ status: "loading" });
    try {
      const response = await api.post("/auth/login/", { email, password });
      setAccessToken(response.data.data.access);
      set({ user: response.data.data.user, status: "authenticated", bootstrapped: true });
    } catch (error) {
      set({ status: "error" });
      throw error;
    }
  },
  register: async (input) => {
    await api.post("/auth/register/", input);
  },
  logout: async () => {
    try {
      await api.post("/auth/logout/");
    } finally {
      setAccessToken(null);
      set({ user: null, status: "idle", bootstrapped: true });
    }
  },
}));
