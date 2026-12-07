import { useState } from "react";
import { useFormContext } from "react-hook-form";
import type { UseFormRegisterReturn } from "react-hook-form";

import type { DatasetCreateFormValues } from "@/lib/components/datasets/datasetCreateForm";
import { Group, Input } from "@/lib/components/inputs/index";

import S3AuthMethodSelector from "./S3AuthMethodSelector";
import {
  createS3AuthenticationFormValues,
  type S3AuthMethod,
} from "./s3StorageForm";

/** Fields, auth selection, and validation for S3-compatible storage. */
export default function S3StorageCreate({
  onStorageChange,
  initialAuthMethod = "accessKeys",
}: {
  onStorageChange: () => void;
  initialAuthMethod?: S3AuthMethod;
}) {
  const { register, getFieldState, setValue } =
    useFormContext<DatasetCreateFormValues>();
  const [authMethod, setAuthMethod] = useState<S3AuthMethod>(initialAuthMethod);

  function registerConnectionField(field: UseFormRegisterReturn) {
    return {
      ...field,
      onChange: (event: Parameters<typeof field.onChange>[0]) => {
        onStorageChange();
        return field.onChange(event);
      },
    };
  }

  function changeAuthMethod(method: S3AuthMethod) {
    setAuthMethod(method);
    onStorageChange();
    setValue(
      "storage.authentication",
      createS3AuthenticationFormValues(method),
      { shouldValidate: true },
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <input
        type="hidden"
        {...register("storage.authentication.method", { value: authMethod })}
      />
      <Group
        name="bucket"
        label="Bucket"
        help="S3 bucket name."
        error={getFieldState("storage.config.bucket").error?.message}
      >
        <Input
          id="bucket"
          {...registerConnectionField(
            register("storage.config.bucket", {
              value: "",
              required: "Bucket is required",
            }),
          )}
        />
      </Group>
      <Group
        name="prefix"
        label="Prefix"
        help="Optional path prefix within the bucket."
      >
        <Input
          id="prefix"
          {...registerConnectionField(
            register("storage.config.prefix", { value: "" }),
          )}
        />
      </Group>
      <Group
        name="endpointUrl"
        label="Endpoint URL"
        help="Optional S3-compatible endpoint."
      >
        <Input
          id="endpointUrl"
          {...registerConnectionField(
            register("storage.config.endpointUrl", { value: "" }),
          )}
        />
      </Group>
      <Group name="region" label="Region" help="Optional AWS region.">
        <Input
          id="region"
          {...registerConnectionField(
            register("storage.config.region", { value: "" }),
          )}
        />
      </Group>
      <S3AuthMethodSelector value={authMethod} onChange={changeAuthMethod} />
      {authMethod === "ambient" ? null : authMethod === "profile" ? (
        <Group
          name="profile"
          label="AWS Profile"
          help="Enter the name of a profile configured on the server."
          error={getFieldState("storage.authentication.profile").error?.message}
        >
          <Input
            id="profile"
            {...registerConnectionField(
              register("storage.authentication.profile", {
                value: "",
                required: "AWS profile is required",
              }),
            )}
          />
        </Group>
      ) : (
        <>
          <Group
            name="accessKeyId"
            label="Access Key ID"
            error={
              getFieldState("storage.authentication.accessKeyId").error?.message
            }
          >
            <Input
              id="accessKeyId"
              type="password"
              autoComplete="new-password"
              {...registerConnectionField(
                register("storage.authentication.accessKeyId", {
                  value: "",
                  required: "Provide both access keys",
                }),
              )}
            />
          </Group>
          <Group
            name="secretAccessKey"
            label="Secret Access Key"
            error={
              getFieldState("storage.authentication.secretAccessKey").error
                ?.message
            }
          >
            <Input
              id="secretAccessKey"
              type="password"
              autoComplete="new-password"
              {...registerConnectionField(
                register("storage.authentication.secretAccessKey", {
                  value: "",
                  required: "Provide both access keys",
                }),
              )}
            />
          </Group>
        </>
      )}
    </div>
  );
}
