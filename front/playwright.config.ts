import { mkdirSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

import { defineConfig, devices } from "playwright/test";

const FRONTEND_HOST = "127.0.0.1";
const FRONTEND_PORT = 3100;
const BACKEND_HOST = "127.0.0.1";
const BACKEND_PORT = 5555;
const FRONTEND_URL = `http://${FRONTEND_HOST}:${FRONTEND_PORT}`;
const BACKEND_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}`;
const defaultDatabaseDirectory = path.join(os.tmpdir(), "whombat-e2e-default");
const requestedDatabaseDirectory = process.env.WHOMBAT_E2E_DIRECTORY;
const resolvedRequestedDirectory = requestedDatabaseDirectory
  ? path.resolve(requestedDatabaseDirectory)
  : undefined;
const isTestOwnedDirectory =
  resolvedRequestedDirectory !== undefined &&
  path.dirname(resolvedRequestedDirectory) === path.resolve(os.tmpdir()) &&
  path.basename(resolvedRequestedDirectory).startsWith("whombat-e2e-");
const databaseDirectory = isTestOwnedDirectory
  ? resolvedRequestedDirectory
  : defaultDatabaseDirectory;
const databasePath = path.join(databaseDirectory, "test.db");
const dataDirectory = path.join(databaseDirectory, "app-data");
const databaseUrl = `sqlite+aiosqlite:///${databasePath}`;
mkdirSync(dataDirectory, { recursive: true });
writeFileSync(
  path.join(dataDirectory, "settings.json"),
  JSON.stringify({ db_url: databaseUrl }),
);

const backendEnvironment = {
  WHOMBAT_DB_URL: databaseUrl,
  WHOMBAT_DATA_DIR: dataDirectory,
  WHOMBAT_DEV: "true",
  WHOMBAT_HOST: BACKEND_HOST,
  WHOMBAT_DOMAIN: BACKEND_HOST,
  WHOMBAT_CORS_ORIGINS: JSON.stringify([FRONTEND_URL]),
  WHOMBAT_PORT: String(BACKEND_PORT),
  WHOMBAT_OPEN_ON_STARTUP: "false",
  WHOMBAT_LOG_TO_FILE: "false",
  WHOMBAT_LOG_TO_STDOUT: "true",
  WHOMBAT_ENCRYPTION_KEYS: '["5nuSYYw8YsVv8IgVycvqPjTHOEDjTLTN1x3GI3J5xt8="]',
  AWS_ACCESS_KEY_ID: "test",
  AWS_SECRET_ACCESS_KEY: "test",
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
      command: "uv run moto_server -H 127.0.0.1 -p 5556",
      cwd: "../back",
      url: "http://127.0.0.1:5556",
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
