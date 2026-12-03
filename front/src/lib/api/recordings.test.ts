import type { AxiosInstance } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

vi.mock("./common", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./common")>();
  return { ...actual, downloadContent: vi.fn() };
});

import { registerRecordingAPI } from "./recordings";

describe("recording API downloads", () => {
  it("downloads media from the selected dataset binding", async () => {
    const get = vi.fn().mockResolvedValue({ data: "audio" });
    const instance = { get } as unknown as AxiosInstance;
    const api = registerRecordingAPI(instance);

    await api.download("recording-uuid", "dataset-uuid");

    expect(get).toHaveBeenCalledWith(
      "/api/v1/audio/datasets/dataset-uuid/recordings/recording-uuid/download/",
      { params: undefined },
    );
  });
});
