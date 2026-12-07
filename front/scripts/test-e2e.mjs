import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontDirectory = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
const databaseDirectory = mkdtempSync(path.join(os.tmpdir(), "whombat-e2e-"));
const databasePath = path.join(databaseDirectory, "test.db");
const environment = {
  ...process.env,
  WHOMBAT_DB_URL: `sqlite+aiosqlite:///${databasePath}`,
};

let exitCode = 1;

try {
  const tests = spawnSync(
    "pnpm",
    ["exec", "playwright", "test", ...process.argv.slice(2)],
    {
      cwd: frontDirectory,
      env: environment,
      stdio: "inherit",
    },
  );

  if (tests.error) throw tests.error;
  exitCode = tests.status ?? 1;
} finally {
  rmSync(databaseDirectory, { recursive: true, force: true });
}

process.exit(exitCode);
