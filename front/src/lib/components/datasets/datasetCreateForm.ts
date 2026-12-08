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
  })
  .transform(({ description, ...dataset }) => ({
    ...dataset,
    ...(description ? { description } : {}),
  }));

export type DatasetCreateFormValues = z.input<typeof DatasetCreateFormSchema>;
