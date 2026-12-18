import { z } from "zod";

import {
  LocalStorageCreateFormSchema,
  LocalStorageCreatePayloadSchema,
} from "./storages/localStorageForm";
import {
  S3StorageCreateFormSchema,
  S3StorageCreatePayloadSchema,
} from "./storages/s3StorageForm";

function assertNever(value: never): never {
  throw new Error(`Unsupported storage form: ${String(value)}`);
}

const DatasetStorageFormInputSchema = z.discriminatedUnion("type", [
  LocalStorageCreateFormSchema,
  S3StorageCreateFormSchema,
]);

export const DatasetStorageFormSchema = DatasetStorageFormInputSchema.transform(
  (storage) => {
    switch (storage.type) {
      case "local":
        return LocalStorageCreatePayloadSchema.parse(storage);
      case "s3":
        return S3StorageCreatePayloadSchema.parse(storage);
      default:
        return assertNever(storage);
    }
  },
);

export const DatasetCreateFormSchema = z
  .object({
    name: z.string().trim().min(1, "Name is required"),
    description: z.string(),
    storage: DatasetStorageFormSchema,
    include_subfolders: z.boolean().default(true),
    tag_recordings_by_folder: z.boolean().default(false),
  })
  .transform(
    ({
      description,
      include_subfolders,
      tag_recordings_by_folder,
      ...dataset
    }) => ({
      ...dataset,
      ...(description ? { description } : {}),
      // Only send the options that differ from the server defaults.
      ...(dataset.storage.config.storage_type === "local" && {
        ...(!include_subfolders && { include_subfolders: false }),
        ...(tag_recordings_by_folder &&
          include_subfolders && {
            tag_recordings_by_folder: true,
          }),
      }),
    }),
  );

export type DatasetCreateFormValues = z.input<typeof DatasetCreateFormSchema>;
