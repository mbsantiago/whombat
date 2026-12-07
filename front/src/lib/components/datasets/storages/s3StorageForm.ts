import { z } from "zod";

import {
  DatasetStorageCreateSchema,
  S3AccessKeySecretsSchema,
  S3DatasetStorageConfigSchema,
  S3ProfileSecretsSchema,
} from "@/lib/schemas/datasets";

export const S3AuthenticationFormSchema = z.discriminatedUnion("method", [
  z.object({
    method: z.literal("accessKeys"),
    accessKeyId: z.string().trim().min(1, "Provide both access keys"),
    secretAccessKey: z.string().trim().min(1, "Provide both access keys"),
  }),
  z.object({
    method: z.literal("profile"),
    profile: z.string().trim().min(1, "AWS profile is required"),
  }),
  z.object({ method: z.literal("ambient") }),
]);

export type S3AuthenticationFormValues = z.input<
  typeof S3AuthenticationFormSchema
>;
export type S3AuthMethod = S3AuthenticationFormValues["method"];

export const S3StorageCreateFormSchema = z.object({
  type: z.literal("s3"),
  config: z.object({
    bucket: z.string().trim().min(1, "Bucket is required"),
    prefix: z.string().optional(),
    endpointUrl: z.string().optional(),
    region: z.string().optional(),
  }),
  authentication: S3AuthenticationFormSchema,
});

export const S3StorageCreatePayloadSchema = S3StorageCreateFormSchema.transform(
  ({ config, authentication }) => {
    const prefix = config.prefix?.trim();
    const endpointUrl = config.endpointUrl?.trim();
    const region = config.region?.trim();

    let secrets: z.infer<typeof DatasetStorageCreateSchema>["secrets"];
    switch (authentication.method) {
      case "accessKeys":
        secrets = S3AccessKeySecretsSchema.parse({
          access_key_id: authentication.accessKeyId,
          secret_access_key: authentication.secretAccessKey,
        });
        break;
      case "profile":
        secrets = S3ProfileSecretsSchema.parse({
          profile: authentication.profile,
        });
        break;
      case "ambient":
        secrets = null;
        break;
      default:
        return assertNever(authentication);
    }

    return DatasetStorageCreateSchema.parse({
      config: S3DatasetStorageConfigSchema.parse({
        storage_type: "s3",
        schema_version: 1,
        bucket: config.bucket,
        ...(prefix ? { prefix } : {}),
        ...(endpointUrl ? { endpoint_url: endpointUrl } : {}),
        ...(region ? { region } : {}),
      }),
      secrets,
    });
  },
);

function assertNever(value: never): never {
  throw new Error(`Unsupported authentication method: ${String(value)}`);
}

export function createS3AuthenticationFormValues(
  method: S3AuthMethod,
): S3AuthenticationFormValues {
  switch (method) {
    case "accessKeys":
      return { method, accessKeyId: "", secretAccessKey: "" };
    case "profile":
      return { method, profile: "" };
    case "ambient":
      return { method };
    default:
      return assertNever(method);
  }
}
