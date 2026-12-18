import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig(({ mode }) => {
  const target =
    loadEnv(mode, "..", "API_").API_TARGET || "http://127.0.0.1:8000";
  return {
    plugins: [react(), tailwind()],
    server: {
      cors: false,
      proxy: { "/api": target, "/docs": target, "/openapi.json": target },
    },
  };
});
