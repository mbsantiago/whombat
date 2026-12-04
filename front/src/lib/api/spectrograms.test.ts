import { describe, expect, it } from "vite-plus/test";

import { DEFAULT_SPECTROGRAM_PARAMETERS } from "@/lib/constants";

import { registerSpectrogramAPI } from "./spectrograms";

describe("spectrogram API URLs", () => {
  const api = registerSpectrogramAPI({ baseUrl: "https://example.test" });

  it("uses the selected dataset binding for spectrograms", () => {
    const url = new URL(
      api.getUrl({
        uuid: "recording-uuid",
        datasetUuid: "dataset-uuid",
        interval: { min: 1, max: 2 },
        ...DEFAULT_SPECTROGRAM_PARAMETERS,
      }),
    );

    expect(url.pathname).toBe(
      "/api/v1/spectrograms/datasets/dataset-uuid/recordings/recording-uuid/",
    );
    expect(url.searchParams.get("start_time")).toBe("1");
    expect(url.searchParams.get("end_time")).toBe("2");
    expect(url.searchParams.has("recording_uuid")).toBe(false);
  });
});
