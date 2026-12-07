import os from "node:os";
import path from "node:path";

import { defineConfig, devices } from "playwright/test";

const FRONTEND_HOST = "127.0.0.1";
const FRONTEND_PORT = 3100;
const BACKEND_HOST = "127.0.0.1";
const BACKEND_PORT = 5555;
const FRONTEND_URL = `http://${FRONTEND_HOST}:${FRONTEND_PORT}`;
const BACKEND_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}`;
const databasePath = path.join(os.tmpdir(), "whombat-e2e-default.db");
const backendEnvironment = {
  WHOMBAT_DB_URL:
    process.env.WHOMBAT_DB_URL ?? `sqlite+aiosqlite:///${databasePath}`,
  WHOMBAT_DEV: "true",
  WHOMBAT_HOST: BACKEND_HOST,
  WHOMBAT_DOMAIN: BACKEND_HOST,
  WHOMBAT_CORS_ORIGINS: JSON.stringify([FRONTEND_URL]),
  WHOMBAT_PORT: String(BACKEND_PORT),
  WHOMBAT_OPEN_ON_STARTUP: "false",
  WHOMBAT_LOG_TO_FILE: "false",
  WHOMBAT_LOG_TO_STDOUT: "true",
};

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [
    ["list"],
    ["html", { outputFolder: "playwright-report", open: "never" }],
  ],
  use: {
    baseURL: FRONTEND_URL,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: "uv run python tests/e2e/seed_admin.py && uv run whombat",
      cwd: "../back",
      url: `${BACKEND_URL}/docs`,
      env: backendEnvironment,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `pnpm exec next dev --hostname ${FRONTEND_HOST} --port ${FRONTEND_PORT}`,
      url: FRONTEND_URL,
      env: {
        NEXT_PUBLIC_BACKEND_HOST: BACKEND_URL,
        WHOMBAT_E2E: "true",
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
