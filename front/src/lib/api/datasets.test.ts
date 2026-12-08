import type { AxiosInstance } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import { registerDatasetAPI } from "./datasets";

const storage = {
  config: {
    storage_type: "s3",
    schema_version: 1,
    bucket: "field-recordings",
  },
  secrets: {
    access_key_id: "test-access-key",
    secret_access_key: "test-secret-key",
  },
} as const;

describe("dataset storage connection API", () => {
  it("sends storage configuration and credentials in the request body", async () => {
    const post = vi.fn().mockResolvedValue({ data: { healthy: true } });
    const api = registerDatasetAPI({
      instance: { post } as unknown as AxiosInstance,
    });

    await expect(api.testStorageConnection(storage)).resolves.toBe(true);

    expect(post).toHaveBeenCalledWith(
      "/api/v1/datasets/storage/check/",
      storage,
    );
  });

  it("returns the backend connection failure result", async () => {
    const post = vi.fn().mockResolvedValue({ data: { healthy: false } });
    const api = registerDatasetAPI({
      instance: { post } as unknown as AxiosInstance,
    });

    await expect(api.testStorageConnection(storage)).resolves.toBe(false);
  });
});
