import { describe, expect, it } from "vite-plus/test";

import { registerAudioAPI } from "./audio";

describe("audio API URLs", () => {
  const api = registerAudioAPI({ baseUrl: "https://example.test" });
  const recording = { uuid: "recording-uuid" };

  it("uses the selected dataset binding for audio streams", () => {
    const url = new URL(
      api.getStreamUrl({
        recording,
        datasetUuid: "dataset-uuid",
        startTime: 1,
        endTime: 2,
      }),
    );

    expect(url.pathname).toBe(
      "/api/v1/audio/datasets/dataset-uuid/recordings/recording-uuid/stream/",
    );
    expect(url.searchParams.get("start_time")).toBe("1");
    expect(url.searchParams.get("end_time")).toBe("2");
    expect(url.searchParams.has("recording_uuid")).toBe(false);
  });

  it("uses the selected dataset binding for audio downloads", () => {
    const url = new URL(
      api.getDownloadUrl({
        recording,
        datasetUuid: "dataset-uuid",
        segment: { min: 1, max: 2 },
      }),
    );

    expect(url.pathname).toBe(
      "/api/v1/audio/datasets/dataset-uuid/recordings/recording-uuid/download/",
    );
    expect(url.searchParams.get("start_time")).toBe("1");
    expect(url.searchParams.get("end_time")).toBe("2");
    expect(url.searchParams.has("recording_uuid")).toBe(false);
  });
});
