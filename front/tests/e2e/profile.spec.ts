import { randomUUID } from "node:crypto";

import { expect, test } from "playwright/test";
import type { Page } from "playwright/test";

const ADMIN_USERNAME = "e2e-admin";
const ADMIN_PASSWORD = "AdminPassword123";
const INITIAL_PASSWORD = "InitialPassword123";
const NEW_PASSWORD = "BrandNewPassword456";

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.locator('input[name="username"]').fill(username);
  await page.locator('input[name="password"]').fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("/");
}

async function createRegularUser(page: Page) {
  const username = `e2e-${randomUUID().replaceAll("-", "").slice(0, 10)}`;
  await signIn(page, ADMIN_USERNAME, ADMIN_PASSWORD);
  await page.goto("/admin");
  await page.getByRole("button", { name: "Create account" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Username").fill(username);
  await dialog.getByLabel("Name", { exact: true }).fill(`Test ${username}`);
  await dialog.getByLabel("Email").fill(`${username}@example.org`);
  await dialog.getByLabel("Password", { exact: true }).fill(INITIAL_PASSWORD);
  await dialog.getByLabel("Confirm password").fill(INITIAL_PASSWORD);
  await dialog.getByRole("button", { name: "Create account" }).click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByRole("row", { name: new RegExp(username) }),
  ).toBeVisible();
  await page.context().clearCookies();
  return username;
}

test("profile link in the user menu opens the profile page from any page", async ({
  page,
}) => {
  const username = await createRegularUser(page);
  await signIn(page, username, INITIAL_PASSWORD);

  // Start from a nested route, where a relative link would resolve wrongly.
  await page.goto("/datasets/");
  await page.getByRole("button", { name: "User", exact: true }).click();
  await page.getByRole("menuitem", { name: "Profile" }).click();

  await expect(page).toHaveURL(/\/profile\/?$/);
  await expect(
    page.getByRole("heading", { name: "Profile" }).first(),
  ).toBeVisible();
  await expect(page.getByText(username, { exact: true }).first()).toBeVisible();
});

test("changes the password from the profile page", async ({ page }) => {
  const username = await createRegularUser(page);
  await signIn(page, username, INITIAL_PASSWORD);

  await page.goto("/profile/");
  await page.getByRole("button", { name: "Change password" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.locator('input[name="password2"]')).toBeVisible();

  // Mismatched confirmation is rejected client-side.
  await dialog.locator('input[name="password"]').fill(NEW_PASSWORD);
  await dialog.locator('input[name="password2"]').fill("somethingElse789");
  await expect(dialog.getByText("Passwords do not match")).toBeVisible();

  // Matching passwords are accepted.
  await dialog.locator('input[name="password2"]').fill(NEW_PASSWORD);
  await expect(dialog.getByText("Passwords do not match")).toBeHidden();
  const response = page.waitForResponse(
    (r) => r.request().method() === "PATCH" && r.url().includes("/users/me"),
  );
  await dialog.getByRole("button", { name: "Change" }).click();
  expect((await response).ok()).toBe(true);

  // The old password no longer works; the new one does.
  await page.context().clearCookies();
  await page.goto("/login");
  await page.locator('input[name="username"]').fill(username);
  await page.locator('input[name="password"]').fill(INITIAL_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/login/);

  await signIn(page, username, NEW_PASSWORD);
  await page.goto("/profile/");
  await expect(page.getByText(username, { exact: true }).first()).toBeVisible();
});
