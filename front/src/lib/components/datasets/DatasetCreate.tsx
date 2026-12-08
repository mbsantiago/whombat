import { zodResolver } from "@hookform/resolvers/zod";
import { useCallback, useRef, useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import type { DefaultValues } from "react-hook-form";

import {
  DatasetCreateFormSchema,
  DatasetStorageFormSchema,
  type DatasetCreateFormValues,
} from "@/lib/components/datasets/datasetCreateForm";
import LocalStorageCreate from "@/lib/components/datasets/storages/LocalStorageCreate";
import S3StorageCreate from "@/lib/components/datasets/storages/S3StorageCreate";
import { DatasetIcon, LinkIcon } from "@/lib/components/icons";
import {
  CardOptions,
  Group,
  Input,
  Submit,
  TextArea,
} from "@/lib/components/inputs/index";
import Button from "@/lib/components/ui/Button";
import type { DatasetCreate } from "@/lib/types";

const STORAGE_OPTIONS = [
  {
    value: "local",
    label: "Local",
    description: "Use recordings from a folder on this computer.",
    icon: DatasetIcon,
  },
  {
    value: "s3",
    label: "S3",
    description: "Read recordings from an S3-compatible bucket.",
    icon: LinkIcon,
  },
] as const;

type DatasetStorageType = (typeof STORAGE_OPTIONS)[number]["value"];

const DEFAULT_VALUES = {
  name: "",
  description: "",
  storage: { type: "local" },
} satisfies DefaultValues<DatasetCreateFormValues>;

/** Shared dataset fields and routing to the selected storage form. */
export default function CreateDataset({
  onCreateDataset,
  onTestStorageConnection,
}: {
  onCreateDataset?: (dataset: DatasetCreate) => void | Promise<unknown>;
  onTestStorageConnection?: (
    storage: DatasetCreate["storage"],
  ) => Promise<boolean>;
}) {
  const methods = useForm<DatasetCreateFormValues, unknown, DatasetCreate>({
    resolver: zodResolver(DatasetCreateFormSchema),
    mode: "onChange",
    shouldUnregister: true,
    defaultValues: DEFAULT_VALUES,
  });

  const {
    register,
    handleSubmit,
    reset,
    getValues,
    setValue,
    trigger,
    formState: { errors },
  } = methods;

  const [storageType, setStorageType] = useState<DatasetStorageType>("local");
  const [connectionState, setConnectionState] = useState<
    "idle" | "checking" | "connected" | "failed" | "invalid"
  >("idle");
  const connectionAttempt = useRef(0);

  const onStorageChange = useCallback(() => {
    connectionAttempt.current += 1;
    setConnectionState("idle");
  }, []);

  const onSubmit = useCallback(
    async (dataset: DatasetCreate) => {
      try {
        await onCreateDataset?.(dataset);
      } catch {
        return;
      }

      reset(DEFAULT_VALUES);
      setStorageType("local");
      onStorageChange();
    },
    [onCreateDataset, onStorageChange, reset],
  );

  const testStorageConnection = useCallback(async () => {
    const attempt = ++connectionAttempt.current;
    setConnectionState("checking");

    try {
      const isValid = await trigger("storage");
      if (attempt !== connectionAttempt.current) return;
      if (!isValid) {
        setConnectionState("invalid");
        return;
      }

      const storage = DatasetStorageFormSchema.parse(getValues("storage"));
      const healthy = onTestStorageConnection
        ? await onTestStorageConnection(storage)
        : false;
      if (attempt === connectionAttempt.current) {
        setConnectionState(healthy ? "connected" : "failed");
      }
    } catch {
      if (attempt === connectionAttempt.current) {
        setConnectionState("failed");
      }
    }
  }, [getValues, onTestStorageConnection, trigger]);

  const selectedStorageForm = (() => {
    switch (storageType) {
      case "local":
        return <LocalStorageCreate onStorageChange={onStorageChange} />;
      case "s3":
        return <S3StorageCreate onStorageChange={onStorageChange} />;
      default:
        throw new Error(`Unsupported storage type: ${String(storageType)}`);
    }
  })();

  return (
    <FormProvider {...methods}>
      <form className="flex flex-col gap-4" onSubmit={handleSubmit(onSubmit)}>
        <Group
          name="name"
          label="Name"
          help="Please provide a name for the dataset."
          error={errors.name?.message}
        >
          <Input id="name" {...register("name")} />
        </Group>
        <Group
          name="description"
          label="Description"
          help="Describe the dataset."
        >
          <TextArea id="description" {...register("description")} />
        </Group>
        <input type="hidden" {...register("storage.type")} />
        <CardOptions
          legend="Storage backend"
          name="dataset-storage-type"
          options={STORAGE_OPTIONS}
          value={storageType}
          onChange={(value) => {
            onStorageChange();
            setStorageType(value);
            setValue("storage.type", value, { shouldValidate: true });
          }}
          columns={2}
        />
        {selectedStorageForm}
        <div className="flex flex-col items-start gap-2">
          <Button
            type="button"
            variant="primary"
            mode="outline"
            onClick={testStorageConnection}
            disabled={connectionState === "checking"}
            className="disabled:cursor-wait disabled:opacity-60"
          >
            {connectionState === "checking"
              ? "Testing connection…"
              : "Test connection"}
          </Button>
          {connectionState !== "idle" && connectionState !== "checking" && (
            <p
              role="status"
              className={
                connectionState === "connected"
                  ? "text-sm text-emerald-800 dark:text-emerald-300"
                  : "text-sm text-red-700 dark:text-red-300"
              }
            >
              {connectionState === "connected"
                ? "Connection successful."
                : connectionState === "invalid"
                  ? "Fix the storage errors above before testing the connection."
                  : "Connection failed. Check the storage configuration, credentials, and permissions."}
            </p>
          )}
        </div>
        <div className="mb-3">
          <Submit>Create Dataset</Submit>
        </div>
      </form>
    </FormProvider>
  );
}
