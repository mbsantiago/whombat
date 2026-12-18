import { describe, expect, it } from "vite-plus/test";

import type { DatasetCreateResult } from "@/lib/types";

import { describeDatasetCreated } from "./registrationSummary";

function result(
  registration?: Partial<NonNullable<DatasetCreateResult["registration"]>>,
): DatasetCreateResult {
  return {
    uuid: "00000000-0000-4000-8000-000000000000",
    name: "demo",
    audio_dir: "/audio",
    description: "",
    recording_count: 0,
    created_on: new Date("2026-01-01T00:00:00Z"),
    registration: registration && {
      files_found: 0,
      registered: 0,
      already_bound: 0,
      duplicates: 0,
      failures: 0,
      failed: [],
      folder_tag_warning: null,
      ...registration,
    },
  };
}

describe("describeDatasetCreated", () => {
  it("falls back to a plain message without a registration summary", () => {
    expect(describeDatasetCreated(result())).toBe("Dataset created");
  });

  it("counts registered and already bound files together", () => {
    expect(
      describeDatasetCreated(result({ registered: 3, already_bound: 2 })),
    ).toBe("Dataset created: 5 files");
  });

  it("reports duplicates and failures instead of hiding them", () => {
    expect(
      describeDatasetCreated(
        result({ registered: 1, duplicates: 2, failures: 1 }),
      ),
    ).toBe("Dataset created: 1 files, 2 duplicates, 1 failed");
  });

  it("appends the folder tag warning", () => {
    expect(
      describeDatasetCreated(
        result({
          registered: 1,
          folder_tag_warning: "No folder tags were added.",
        }),
      ),
    ).toBe("Dataset created: 1 files. No folder tags were added.");
  });
});
