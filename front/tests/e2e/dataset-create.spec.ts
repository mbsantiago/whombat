import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, test } from "playwright/test";
import type { Page } from "playwright/test";

const ADMIN_USERNAME = "e2e-admin";
const ADMIN_PASSWORD = "AdminPassword123";
const S3_ENDPOINT = "http://127.0.0.1:5556";

function uniqueName(kind: string) {
  return `${kind} dataset ${randomUUID().slice(0, 8)}`;
}

async function signIn(page: Page) {
  await page.goto("/login");
  await page.locator('input[name="username"]').fill(ADMIN_USERNAME);
  await page.locator('input[name="password"]').fill(ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("/");
}

async function openCreateDataset(page: Page) {
  await page.goto("/datasets");
  await page.getByRole("button", { name: "Create" }).click();
  await expect(page.getByLabel("Name", { exact: true })).toBeVisible();
}

async function fillDatasetName(page: Page, name: string) {
  await page.getByLabel("Name", { exact: true }).fill(name);
}

async function expectDatasetRegistered(page: Page, name: string) {
  await page.waitForURL(/\/datasets\/detail\//);
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Dataset Overview" }),
  ).toBeVisible();

  await expect(
    page.getByText("Recordings", { exact: true }).locator("xpath=../div/span"),
  ).toHaveText(/[1-9]/);
}

async function expectCreationResponse(page: Page) {
  return page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/api/v1/datasets/"),
  );
}

async function expectSameRow(page: Page, first: string, second: string) {
  const firstBox = await page.getByLabel(first, { exact: true }).boundingBox();
  const secondBox = await page
    .getByLabel(second, { exact: true })
    .boundingBox();

  expect(firstBox).not.toBeNull();
  expect(secondBox).not.toBeNull();
  expect(Math.abs(firstBox!.y - secondBox!.y)).toBeLessThan(8);
}

test.beforeEach(async ({ page }) => {
  await signIn(page);
});

test("creates a local dataset and registers its recordings", async ({
  page,
}) => {
  const name = uniqueName("Local");
  const audioDirectory = path.resolve(process.cwd(), "../back/tests/data");
  await openCreateDataset(page);
  await fillDatasetName(page, name);
  await page.getByLabel("Audio Directory").fill(audioDirectory);
  const storageCheckResponse = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/api/v1/datasets/storage/check/"),
  );
  await page.getByRole("button", { name: "Test connection" }).click();
  expect(await (await storageCheckResponse).json()).toEqual({ healthy: true });
  await expect(page.getByRole("status")).toHaveText("Connection successful.");

  const createdResponse = expectCreationResponse(page);
  await page.getByRole("button", { name: "Create Dataset" }).click();
  const dataset = await (await createdResponse).json();
  expect(dataset.name).toBe(name);
  expect(dataset.storage.config.storage_type).toBe("local");

  await expectDatasetRegistered(page, name);
});

test("creates an S3 dataset and registers its recordings", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const name = uniqueName("S3");
  const bucket = `whombat-e2e-${randomUUID().replaceAll("-", "").slice(0, 16)}`;
  const bucketResponse = await page.request.put(`${S3_ENDPOINT}/${bucket}`);
  expect(bucketResponse.ok()).toBeTruthy();

  const audio = readFileSync(
    path.resolve(process.cwd(), "../back/tests/data/bats.wav"),
  );
  const audioResponse = await page.request.put(
    `${S3_ENDPOINT}/${bucket}/calls/bats.wav`,
    { data: audio },
  );
  expect(audioResponse.ok()).toBeTruthy();

  await openCreateDataset(page);
  await fillDatasetName(page, name);
  await page.getByText("S3", { exact: true }).click();
  const bucketInput = page.getByRole("textbox", {
    name: "Bucket",
    exact: true,
  });
  await expect(bucketInput).toBeVisible();
  const dialogBox = await page.getByRole("dialog").boundingBox();
  expect(dialogBox?.width).toBeGreaterThan(900);
  await expectSameRow(page, "Bucket", "Prefix");
  await expectSameRow(page, "Region", "Endpoint URL");
  await expectSameRow(page, "Access Key ID", "Secret Access Key");

  await page.setViewportSize({ width: 800, height: 900 });
  const bucketBox = await page
    .getByLabel("Bucket", { exact: true })
    .boundingBox();
  const prefixBox = await page
    .getByLabel("Prefix", { exact: true })
    .boundingBox();
  expect(prefixBox!.y).toBeGreaterThan(bucketBox!.y);
  await page.setViewportSize({ width: 1440, height: 900 });

  await bucketInput.fill(bucket);
  await page.getByLabel("Endpoint URL").fill(S3_ENDPOINT);
  await page.getByLabel("Region").fill("us-east-1");
  await page.getByText("Ambient credentials", { exact: true }).click();
  await page.getByRole("button", { name: "Test connection" }).click();
  await expect(page.getByRole("status")).toHaveText("Connection successful.");
  const createdResponse = expectCreationResponse(page);
  await page.getByRole("button", { name: "Create Dataset" }).click();
  const dataset = await (await createdResponse).json();
  expect(dataset.name).toBe(name);
  expect(dataset.storage.config).toMatchObject({
    storage_type: "s3",
    bucket,
    endpoint_url: S3_ENDPOINT,
  });
  expect(dataset).not.toHaveProperty("secrets");

  await expectDatasetRegistered(page, name);
});
