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

export const DatasetCreateSchema = z.object({
  uuid: z.string().uuid().optional(),
  name: z.string().min(1),
  audio_dir: z.string(),
  description: z.string().optional(),
});

export const DatasetUpdateSchema = z.object({
  name: z.string().min(1).optional(),
  description: z.string().optional(),
});

export const DatasetImportSchema = z.object({
  dataset: FileSchema,
  audio_dir: z.string(),
});
