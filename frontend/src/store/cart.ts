import { create } from "zustand";

import { api, type CartPayload, type Envelope } from "@/lib/api";

const TOKEN_KEY = "ujjain_cart_token";

function storedToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function saveToken(token: string | null): void {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be blocked; the cart still works for this page load.
  }
}

function headers(token: string | null): Record<string, string> {
  return token ? { "X-Cart-Token": token } : {};
}

interface CartState {
  cart: CartPayload | null;
  token: string | null;
  loading: boolean;
  fetchCart: () => Promise<void>;
  addItem: (productId: string, quantity?: number) => Promise<void>;
  updateItem: (itemId: string, quantity: number) => Promise<void>;
  removeItem: (itemId: string) => Promise<void>;
  clear: () => Promise<void>;
  merge: () => Promise<void>;
}

export const useCartStore = create<CartState>((set, get) => ({
  cart: null,
  token: storedToken(),
  loading: false,

  fetchCart: async () => {
    set({ loading: true });
    try {
      const response = await api.get<Envelope<CartPayload>>("/cart/", {
        headers: headers(get().token),
      });
      set({ cart: response.data.data });
    } finally {
      set({ loading: false });
    }
  },

  addItem: async (productId, quantity = 1) => {
    const response = await api.post<Envelope<CartPayload>>(
      "/cart/items/",
      { product_id: productId, quantity },
      { headers: headers(get().token) },
    );
    const token = response.headers["x-cart-token"] as string | undefined;
    if (token) {
      saveToken(token);
      set({ token });
    }
    set({ cart: response.data.data });
  },

  updateItem: async (itemId, quantity) => {
    const response = await api.patch<Envelope<CartPayload>>(
      `/cart/items/${itemId}/`,
      { quantity },
      { headers: headers(get().token) },
    );
    set({ cart: response.data.data });
  },

  removeItem: async (itemId) => {
    const response = await api.delete<Envelope<CartPayload>>(
      `/cart/items/${itemId}/`,
      { headers: headers(get().token) },
    );
    set({ cart: response.data.data });
  },

  clear: async () => {
    const response = await api.delete<Envelope<CartPayload>>("/cart/", {
      headers: headers(get().token),
    });
    set({ cart: response.data.data });
  },

  merge: async () => {
    const token = get().token;
    if (!token) return;
    const response = await api.post<Envelope<CartPayload>>("/cart/merge/", {
      cart_token: token,
    });
    saveToken(null);
    set({ token: null, cart: response.data.data });
  },
}));
