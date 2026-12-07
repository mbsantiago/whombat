import { useFormContext } from "react-hook-form";

import type { DatasetCreateFormValues } from "@/lib/components/datasets/datasetCreateForm";
import { Group, Input } from "@/lib/components/inputs/index";

/** Fields and validation for local filesystem storage. */
export default function LocalStorageCreate({
  onStorageChange,
}: {
  onStorageChange: () => void;
}) {
  const { register, getFieldState } = useFormContext<DatasetCreateFormValues>();
  const audioDirField = register("storage.config.audioDir", {
    value: "",
    required: "Audio directory is required",
  });

  return (
    <Group
      name="audioDir"
      label="Audio Directory"
      help="Provide the path to the folder where the dataset recordings reside."
      error={getFieldState("storage.config.audioDir").error?.message}
    >
      <Input
        id="audioDir"
        {...audioDirField}
        onChange={(event) => {
          onStorageChange();
          return audioDirField.onChange(event);
        }}
      />
    </Group>
  );
}
