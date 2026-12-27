import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  forbidOnly: !!process.env.CI,
  reporter: "list",
  workers: 2,
  timeout: 60_000,
  use: { baseURL: "http://127.0.0.1:4173", ...devices["Desktop Chrome"] },
  webServer: { command: "npm start", url: "http://127.0.0.1:4173", reuseExistingServer: !process.env.CI },
});
