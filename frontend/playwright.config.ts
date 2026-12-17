import { defineConfig } from "@playwright/test";
export default defineConfig({
  testMatch: "**/*.e2e.ts",
  use: { channel: "chrome", baseURL: "http://127.0.0.1:5173" },
  webServer: [
    {
      command: "cd ../backend && .venv/bin/uvicorn app.main:app",
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: true,
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --strictPort",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: true,
    },
  ],
});
