import { z } from "zod";

import {
  DatasetStorageCreateSchema,
  LocalDatasetStorageConfigSchema,
} from "@/lib/schemas/datasets";

export const LocalStorageCreateFormSchema = z.object({
  type: z.literal("local"),
  config: z.object({
    audioDir: z.string().refine((value) => Boolean(value.trim()), {
      message: "Audio directory is required",
    }),
  }),
});

export const LocalStorageCreatePayloadSchema =
  LocalStorageCreateFormSchema.transform(({ config }) =>
    DatasetStorageCreateSchema.parse({
      config: LocalDatasetStorageConfigSchema.parse({
        storage_type: "local",
        schema_version: 1,
        base_dir: config.audioDir,
      }),
      secrets: null,
    }),
  );
