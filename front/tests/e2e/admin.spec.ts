import { randomUUID } from "node:crypto";

import { expect, test } from "playwright/test";
import type { Page } from "playwright/test";

const ADMIN_USERNAME = "e2e-admin";
const ADMIN_PASSWORD = "AdminPassword123";
const INITIAL_PASSWORD = "InitialPassword123";
const REPLACEMENT_PASSWORD = "ReplacementPassword123";

function uniqueUsername() {
  return `e2e-${randomUUID().replaceAll("-", "").slice(0, 10)}`;
}

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.locator('input[name="username"]').fill(username);
  await page.locator('input[name="password"]').fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("/");
}

async function openAdminAccounts(page: Page) {
  await signIn(page, ADMIN_USERNAME, ADMIN_PASSWORD);
  await page.goto("/admin");
  await expect(
    page.getByRole("heading", { name: "User accounts" }),
  ).toBeVisible();
}

async function createAccount(
  page: Page,
  username: string,
  password = INITIAL_PASSWORD,
) {
  await page.getByRole("button", { name: "Create account" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Username").fill(username);
  await dialog.getByLabel("Name", { exact: true }).fill(`Test ${username}`);
  await dialog.getByLabel("Email").fill(`${username}@example.org`);
  await dialog.getByLabel("Password", { exact: true }).fill(password);
  await dialog.getByLabel("Confirm password").fill(password);
  await dialog.getByRole("button", { name: "Create account" }).click();

  const row = page.getByRole("row", { name: new RegExp(username) });
  await expect(dialog).toBeHidden();
  await expect(row).toBeVisible();
  return row;
}

test("creates and searches for an account", async ({ page }) => {
  const username = uniqueUsername();
  await openAdminAccounts(page);
  await createAccount(page, username);

  await page
    .getByRole("searchbox", { name: "Search user accounts" })
    .fill(username);

  const row = page.getByRole("row", { name: new RegExp(username) });
  await expect(row).toBeVisible();
  await expect(row).toContainText("Active");
  await expect(row).toContainText("User");
  await expect(
    page.getByRole("row", { name: new RegExp(ADMIN_USERNAME) }),
  ).toHaveCount(0);
});

test("deactivates and reactivates an account with confirmation", async ({
  page,
}) => {
  const username = uniqueUsername();
  await openAdminAccounts(page);
  const row = await createAccount(page, username);

  await row.getByRole("button", { name: "Account status: Active" }).click();
  await page.getByRole("menuitem", { name: "Deactivate account" }).click();
  let dialog = page.getByRole("dialog");
  await expect(dialog).toContainText(
    "This user will no longer be able to sign in, but their work will remain registered.",
  );
  await dialog.getByRole("button", { name: "Confirm deactivation" }).click();
  await page.getByRole("button", { name: "Show inactive users" }).click();
  await expect(row).toContainText("Inactive");

  await row.getByRole("button", { name: "Account status: Inactive" }).click();
  await page.getByRole("menuitem", { name: "Reactivate account" }).click();
  dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Confirm reactivation" }).click();
  await expect(row).toContainText("Active");
});

test("replaces a password and signs in with the new password", async ({
  page,
}) => {
  const username = uniqueUsername();
  await openAdminAccounts(page);
  const row = await createAccount(page, username);

  await row.getByRole("button", { name: "Set password" }).click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByLabel("New password", { exact: true })
    .fill(REPLACEMENT_PASSWORD);
  await dialog.getByLabel("Confirm new password").fill(REPLACEMENT_PASSWORD);
  await dialog.getByRole("button", { name: "Replace password" }).click();
  await expect(dialog.getByRole("status")).toContainText("Password replaced");
  await dialog.getByRole("button", { name: "Done" }).click();

  await page.context().clearCookies();
  await signIn(page, username, REPLACEMENT_PASSWORD);
  await page.goto("/profile");
  await expect(page.getByText(username, { exact: true })).toBeVisible();
});

test("denies account-management access to a regular user", async ({ page }) => {
  const username = uniqueUsername();
  await openAdminAccounts(page);
  await createAccount(page, username);

  await page.context().clearCookies();
  await signIn(page, username, INITIAL_PASSWORD);
  await page.goto("/admin");
  await expect(
    page.getByRole("heading", { name: "Access denied" }),
  ).toBeVisible();
});
