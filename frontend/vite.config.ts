import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "VITE_");
  const target = env.VITE_BACKEND_PROXY || "http://127.0.0.1:8000";

  return {
    plugins: [react()],
    resolve: {
      alias: {
        "@": new URL("./src", import.meta.url).pathname,
      },
    },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        "/api": {
          target,
          changeOrigin: true,
        },
        "/media": {
          target,
          changeOrigin: true,
        },
        "/ws": {
          target,
          ws: true,
          changeOrigin: true,
        },
      },
    },
  };
});
