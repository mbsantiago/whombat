import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

const { recordingApi, notesApi } = vi.hoisted(() => ({
  recordingApi: {
    get: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    addTag: vi.fn(),
    removeTag: vi.fn(),
    addNote: vi.fn(),
    removeNote: vi.fn(),
    addFeature: vi.fn(),
    updateFeature: vi.fn(),
    removeFeature: vi.fn(),
    download: vi.fn(),
  },
  notesApi: { update: vi.fn() },
}));

vi.mock("@/app/api", () => ({
  default: { recordings: recordingApi, notes: notesApi },
}));

import useRecording from "./useRecording";

const uuid = "00000000-0000-4000-8000-000000000001";
const recording = {
  uuid,
  hash: "recording-hash",
  duration: 10,
  channels: 1,
  samplerate: 44100,
  time_expansion: 1,
  rights: null,
  created_on: new Date("2026-01-01T00:00:00Z"),
  path: "audio/recording.wav",
};

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

afterEach(() => {
  vi.clearAllMocks();
});

describe("useRecording cache updates", () => {
  it("preserves the current locator and invalidates other dataset detail caches", async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const otherRecording = { ...recording, path: "alternate/recording.wav" };
    client.setQueryData(["recording-detail:dataset-a", uuid], recording);
    client.setQueryData(["recording-detail:dataset-b", uuid], otherRecording);
    recordingApi.update.mockResolvedValue({
      uuid,
      hash: recording.hash,
      duration: recording.duration,
      channels: recording.channels,
      samplerate: recording.samplerate,
      time_expansion: recording.time_expansion,
      created_on: recording.created_on,
      rights: "updated",
    });

    const { result } = renderHook(
      () =>
        useRecording({
          uuid,
          datasetUuid: "dataset-a",
          recording,
        }),
      { wrapper: wrapperFor(client) },
    );

    await act(async () => {
      await result.current.update.mutateAsync({ rights: "updated" });
    });

    const updated = client.getQueryData<typeof recording>([
      "recording-detail:dataset-a",
      uuid,
    ]);
    expect(updated?.rights).toBe("updated");
    expect(updated?.path).toBe(recording.path);
    expect(
      client.getQueryState(["recording-detail:dataset-b", uuid])?.isInvalidated,
    ).toBe(true);

    client.clear();
  });
});
