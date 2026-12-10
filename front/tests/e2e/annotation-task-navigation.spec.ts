import { randomUUID } from "node:crypto";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

import { expect, test } from "playwright/test";
import type { APIRequestContext, Page } from "playwright/test";

const ADMIN_USERNAME = "e2e-admin";
const ADMIN_PASSWORD = "AdminPassword123";
const BACKEND_URL = "http://127.0.0.1:5555";
const SAMPLE_RATE = 8000;

/**
 * A one second mono 16-bit WAV file, about 16 kB. The seed makes the audio
 * unique, because recordings with the same content are the same recording.
 */
function tinyWav(seed: number): Buffer {
  const dataSize = SAMPLE_RATE * 2;
  const header = Buffer.alloc(44);
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + dataSize, 4);
  header.write("WAVEfmt ", 8);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(1, 20);
  header.writeUInt16LE(1, 22);
  header.writeUInt32LE(SAMPLE_RATE, 24);
  header.writeUInt32LE(SAMPLE_RATE * 2, 28);
  header.writeUInt16LE(2, 32);
  header.writeUInt16LE(16, 34);
  header.write("data", 36);
  header.writeUInt32LE(dataSize, 40);
  const data = Buffer.alloc(dataSize);
  data.writeInt16LE(seed, 0);
  return Buffer.concat([header, data]);
}

type Task = { uuid: string; path: string };

type Seed = {
  projectUuid: string;
  otherProjectUuid: string;
  tasks: Task[];
  /** Sound event annotation on the first task. */
  soundEventAnnotationUuid: string;
  /** Task of the other project. */
  otherTaskUuid: string;
};

async function json<T>(response: {
  ok(): boolean;
  text(): Promise<string>;
  json(): Promise<T>;
}) {
  expect(response.ok(), await response.text()).toBeTruthy();
  return response.json();
}

async function createProject(request: APIRequestContext, name: string) {
  const project = await json<{ uuid: string }>(
    await request.post(`${BACKEND_URL}/api/v1/annotation_projects/`, {
      data: { name, description: "Seeded by an end-to-end test" },
    }),
  );
  return project.uuid;
}

async function createTasks(
  request: APIRequestContext,
  projectUuid: string,
  recordings: { uuid: string; path: string }[],
): Promise<Task[]> {
  const clips = await json<{ uuid: string; recording: { uuid: string } }[]>(
    await request.post(`${BACKEND_URL}/api/v1/clips/`, {
      data: recordings.map((recording) => [
        recording.uuid,
        { start_time: 0, end_time: 0.5 },
      ]),
    }),
  );
  const tasks = await json<{ uuid: string }[]>(
    await request.post(`${BACKEND_URL}/api/v1/annotation_tasks/`, {
      params: { annotation_project_uuid: projectUuid },
      data: clips.map((clip) => clip.uuid),
    }),
  );
  const pathOf = new Map(recordings.map((r) => [r.uuid, r.path]));
  const clipPaths = new Map(
    clips.map((clip) => [clip.uuid, pathOf.get(clip.recording.uuid)!]),
  );
  // Tasks are returned in the order of their clips.
  return tasks.map((task, index) => ({
    uuid: task.uuid,
    path: clipPaths.get(clips[index].uuid)!,
  }));
}

/** Seed one dataset of tiny recordings and two annotation projects. */
async function seed(request: APIRequestContext): Promise<Seed> {
  const root = mkdtempSync(path.join(os.tmpdir(), "whombat-e2e-audio-"));
  for (const [index, file] of [
    "north/a.wav",
    "south/b.wav",
    "Southern/c.wav",
  ].entries()) {
    mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
    writeFileSync(path.join(root, file), tinyWav(index + 1));
  }

  const dataset = await json<{ uuid: string }>(
    await request.post(`${BACKEND_URL}/api/v1/datasets/`, {
      data: {
        name: `Navigation ${randomUUID().slice(0, 8)}`,
        storage: {
          config: {
            storage_type: "local",
            schema_version: 1,
            base_dir: root,
          },
          secrets: null,
        },
      },
    }),
  );

  const page = await json<{ items: { uuid: string; path: string }[] }>(
    await request.get(`${BACKEND_URL}/api/v1/recordings/`, {
      params: { limit: 10, dataset__eq: dataset.uuid },
    }),
  );
  expect(page.items).toHaveLength(3);

  const projectUuid = await createProject(
    request,
    `Navigation ${randomUUID().slice(0, 8)}`,
  );
  const otherProjectUuid = await createProject(
    request,
    `Other ${randomUUID().slice(0, 8)}`,
  );
  const tasks = await createTasks(request, projectUuid, page.items);
  const [otherTask] = await createTasks(
    request,
    otherProjectUuid,
    page.items.slice(0, 1),
  );

  const clipAnnotation = await json<{ uuid: string }>(
    await request.get(
      `${BACKEND_URL}/api/v1/annotation_tasks/detail/clip_annotation/`,
      { params: { annotation_task_uuid: tasks[0].uuid } },
    ),
  );
  const soundEventAnnotation = await json<{ uuid: string }>(
    await request.post(`${BACKEND_URL}/api/v1/sound_event_annotations/`, {
      params: { clip_annotation_uuid: clipAnnotation.uuid },
      data: {
        geometry: { type: "BoundingBox", coordinates: [0.1, 100, 0.3, 2000] },
        tags: [],
      },
    }),
  );

  return {
    projectUuid,
    otherProjectUuid,
    tasks,
    soundEventAnnotationUuid: soundEventAnnotation.uuid,
    otherTaskUuid: otherTask.uuid,
  };
}

async function signIn(page: Page) {
  await page.goto("/login");
  await page.locator('input[name="username"]').fill(ADMIN_USERNAME);
  await page.locator('input[name="password"]').fill(ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("/");
}

function currentTaskUuid(page: Page) {
  return new URL(page.url()).searchParams.get("annotation_task_uuid");
}

async function openAnnotationScreen(page: Page, seed: Seed) {
  await page.goto(
    `/annotation_projects/detail/annotation/?annotation_project_uuid=${seed.projectUuid}&annotation_task_uuid=${seed.tasks[0].uuid}`,
  );
  await expect(
    page.getByRole("button", { name: "Go to", exact: true }),
  ).toBeVisible();
}

async function goTo(page: Page, option: string, value: string) {
  await page.getByRole("button", { name: "Go to", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: /Task|annotation/ }).first().click();
  await page.getByRole("option", { name: option, exact: true }).click();
  await dialog.getByLabel(`${option} UUID`).fill(value);
  await dialog.getByRole("button", { name: "Go", exact: true }).click();
}

let seeded: Seed;

test.beforeAll(async ({ playwright }) => {
  const context = await playwright.request.newContext();
  const login = await context.post(`${BACKEND_URL}/api/v1/auth/login`, {
    form: { username: ADMIN_USERNAME, password: ADMIN_PASSWORD },
  });
  expect(login.ok(), await login.text()).toBeTruthy();
  seeded = await seed(context);
  await context.dispose();
});

test.beforeEach(async ({ page }) => {
  await signIn(page);
});

test("recording path search narrows n and p to the matching tasks", async ({
  page,
}) => {
  await openAnnotationScreen(page, seeded);
  await page.getByRole("button", { name: "Filter" }).click();
  await page.getByRole("button", { name: "Add filter" }).click();
  await page.getByRole("button", { name: /^Recording path/ }).click();
  // The filter is only applied once the search is submitted.
  await page.getByRole("searchbox", { name: "Recording path" }).fill("SOUTH");
  await page.keyboard.press("Enter");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: /Filter/ })).toContainText("1");

  const southTasks = seeded.tasks
    .filter((task) => task.path.toLowerCase().includes("south"))
    .map((task) => task.uuid);
  expect(southTasks).toHaveLength(2);

  await page.keyboard.press("n");
  await expect
    .poll(() => southTasks.includes(currentTaskUuid(page) ?? ""))
    .toBe(true);
  await page.keyboard.press("n");
  await page.keyboard.press("p");
  await expect
    .poll(() => southTasks.includes(currentTaskUuid(page) ?? ""))
    .toBe(true);
});

test("Go to opens a task from a sound event annotation", async ({ page }) => {
  await openAnnotationScreen(page, seeded);
  await goTo(page, "Sound event annotation", seeded.soundEventAnnotationUuid);
  await expect
    .poll(() => currentTaskUuid(page))
    .toBe(seeded.tasks[0].uuid);
});

test("Go to says a UUID from another project is not found here", async ({
  page,
}) => {
  await openAnnotationScreen(page, seeded);
  await goTo(page, "Task", seeded.otherTaskUuid);
  await expect(page.getByRole("dialog").getByRole("alert")).toHaveText(
    "Not found in this project.",
  );
  expect(currentTaskUuid(page)).toBe(seeded.tasks[0].uuid);
});

test("Go to rejects an invalid UUID without a request", async ({ page }) => {
  await openAnnotationScreen(page, seeded);
  const requests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/detail/")) requests.push(request.url());
  });
  await goTo(page, "Task", "not-a-uuid");
  await expect(page.getByRole("dialog").getByRole("alert")).toHaveText("That is not a valid UUID.");
  expect(requests).toEqual([]);
});
