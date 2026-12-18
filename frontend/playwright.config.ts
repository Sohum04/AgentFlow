import { defineConfig } from "@playwright/test";
export default defineConfig({
  testMatch: "**/*.e2e.ts",
  use: { channel: "chrome", baseURL: "http://127.0.0.1:5181" },
  webServer: [
    {
      command: "cd ../backend && exec .venv/bin/python browser_server.py",
      url: "http://127.0.0.1:8011/api/v1/health",
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    {
      command:
        "API_TARGET=http://127.0.0.1:8011 npm run dev -- --port 5181 --host 127.0.0.1 --strictPort",
      url: "http://127.0.0.1:5181",
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
  ],
});
