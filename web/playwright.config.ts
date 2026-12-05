import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.ELLIOTTLENS_E2E_BASE_URL ?? "http://127.0.0.1:5173",
    headless: true,
  },
});
