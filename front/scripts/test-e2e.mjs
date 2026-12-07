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

let exitCode = 1;

try {
  const tests = spawnSync(
    "pnpm",
    ["exec", "playwright", "test", ...process.argv.slice(2)],
    {
      cwd: frontDirectory,
      env: {
        ...process.env,
        WHOMBAT_E2E_DIRECTORY: databaseDirectory,
      },
      stdio: "inherit",
    },
  );

  if (tests.error) throw tests.error;
  exitCode = tests.status ?? 1;
} finally {
  rmSync(databaseDirectory, { recursive: true, force: true });
}

process.exitCode = exitCode;
