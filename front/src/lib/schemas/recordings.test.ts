import { describe, expect, it } from "vite-plus/test";

import { ClipSchema } from "./clips";
import { RecordingListItemSchema } from "./recordings";

const recording = {
  uuid: "c267ef04-3490-4b37-bc1e-71eece770f0e",
  hash: "sha256:example",
  duration: 1,
  channels: 1,
  samplerate: 22050,
  created_on: "2026-01-01T00:00:00Z",
};

describe("RecordingListItemSchema", () => {
  it("preserves the path within the selected dataset", () => {
    const path = "site/recording.wav";
    expect(RecordingListItemSchema.parse({ ...recording, path }).path).toBe(
      path,
    );
  });
});

describe("ClipSchema", () => {
  it("accepts a recording without a path", () => {
    const result = ClipSchema.safeParse({
      uuid: "9657b9ce-ea2d-4cdc-86b5-4c13e81b28c0",
      recording,
      start_time: 0,
      end_time: 1,
      created_on: "2026-01-01T00:00:00Z",
    });
    expect(result.success).toBe(true);
  });
});
