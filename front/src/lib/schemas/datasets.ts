"use client";

import { z } from "zod";

import { FileSchema } from "./common";

export const DatasetSchema = z.object({
  uuid: z.string().uuid(),
  name: z.string(),
  audio_dir: z.string().nullable(),
  storage: z
    .object({ config: z.record(z.string(), z.unknown()) })
    .nullable()
    .optional(),
  description: z.string().nullable().default(""),
  recording_count: z.number().int().default(0),
  created_on: z.coerce.date(),
});

export const LocalDatasetStorageConfigSchema = z.strictObject({
  storage_type: z.literal("local"),
  schema_version: z.literal(1),
  base_dir: z.string(),
});

export const S3DatasetStorageConfigSchema = z.strictObject({
  storage_type: z.literal("s3"),
  schema_version: z.literal(1),
  bucket: z.string(),
  prefix: z.string().optional(),
  endpoint_url: z.string().optional(),
  region: z.string().optional(),
});

export const LocalDatasetStorageSecretsSchema = z.null();

export const S3AccessKeySecretsSchema = z.strictObject({
  access_key_id: z.string(),
  secret_access_key: z.string(),
});

export const S3ProfileSecretsSchema = z.strictObject({
  profile: z.string(),
});

export const S3DatasetStorageSecretsSchema = z.union([
  S3AccessKeySecretsSchema,
  S3ProfileSecretsSchema,
  z.null(),
]);

export const DatasetStorageCreateSchema = z.union([
  z.strictObject({
    config: LocalDatasetStorageConfigSchema,
    secrets: LocalDatasetStorageSecretsSchema,
  }),
  z.strictObject({
    config: S3DatasetStorageConfigSchema,
    secrets: S3DatasetStorageSecretsSchema,
  }),
]);

export const DatasetStorageCheckSchema = z.object({
  healthy: z.boolean(),
});

export const DatasetCreateSchema = z.object({
  name: z.string().min(1),
  description: z.string().optional(),
  storage: DatasetStorageCreateSchema,
  /** Register audio in folders below the storage root. Server default: true. */
  include_subfolders: z.boolean().optional(),
  /** Tag recordings with their top-level folder. Server default: false. */
  tag_recordings_by_folder: z.boolean().optional(),
});

export const DatasetRegistrationFailureSchema = z.object({
  locator: z.string(),
  code: z.string(),
  stage: z.string(),
});

export const DatasetRegistrationSummarySchema = z.object({
  files_found: z.number().int().default(0),
  registered: z.number().int().default(0),
  already_bound: z.number().int().default(0),
  duplicates: z.number().int().default(0),
  failures: z.number().int().default(0),
  failed: z.array(DatasetRegistrationFailureSchema).default([]),
  folder_tag_warning: z.string().nullable().default(null),
});

export const DatasetCreateResultSchema = DatasetSchema.extend({
  registration: DatasetRegistrationSummarySchema.optional(),
});

export const DatasetUpdateSchema = z.object({
  name: z.string().min(1).optional(),
  description: z.string().optional(),
});

export const DatasetImportSchema = z.object({
  dataset: FileSchema,
  audio_dir: z.string(),
});

export const DatasetDirectorySchema = z.object({
  name: z.string(),
  path: z.string(),
  absolute: z.string(),
});

export const DatasetDirectoryBrowseSchema = z.object({
  path: z.string(),
  absolute: z.string(),
  parent: z.string().nullable(),
  directories: z.array(DatasetDirectorySchema),
});
