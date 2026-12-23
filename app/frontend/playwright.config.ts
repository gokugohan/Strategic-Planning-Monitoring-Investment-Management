import { defineConfig } from "@playwright/test";

/*
 * Browser tests of the main paths. They write records, so they expect a back
 * end with throwaway data (seed_initial, seed_workflows, seed_full_demo) and
 * never the development ports 3000 and 8001. See docs/operations.md.
 */
export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 1, // one database, and some paths change what others read
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3011",
    channel: process.env.E2E_CHANNEL ?? "chrome", // the browser already installed
    trace: "retain-on-failure",
  },
});
