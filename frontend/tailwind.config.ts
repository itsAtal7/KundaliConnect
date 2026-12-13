import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        burgundy: "#721F24",
        maroon: "#501519",
        gold: "#C49A55",
        ivory: "#FFF8ED",
        cream: "#F5E8D4",
        brown: "#38251F",
        "warm-grey": "#85756A",
        "soft-beige": "#E7D5BA",
      },
      fontFamily: {
        serif: ['"Cormorant Garamond"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 18px 40px -24px rgba(56, 37, 31, 0.35)",
      },
    },
  },
  plugins: [],
} satisfies Config;
