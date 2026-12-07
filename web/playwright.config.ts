import { defineConfig, devices } from "@playwright/test";

const externalBaseUrl = process.env.ELLIOTTLENS_E2E_BASE_URL;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: externalBaseUrl ?? "http://127.0.0.1:5173",
    headless: true,
  },
  // P16.5: start the Vite dev server unless one is already running (local) or an external
  // URL is given; CI starts it here.
  webServer: externalBaseUrl
    ? undefined
    : {
        command: "npx vite --host 127.0.0.1 --port 5173 --strictPort",
        url: "http://127.0.0.1:5173",
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
      },
});
