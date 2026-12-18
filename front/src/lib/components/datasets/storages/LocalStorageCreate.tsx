import { Controller, useFormContext } from "react-hook-form";

import type { DatasetCreateFormValues } from "@/lib/components/datasets/datasetCreateForm";
import FolderPicker from "@/lib/components/inputs/FolderPicker";
import { Group, Input } from "@/lib/components/inputs/index";
import type { DatasetDirectory, DatasetDirectoryBrowse } from "@/lib/types";

/**
 * Fields and validation for local filesystem storage.
 *
 * When `browseDirectories` is given the audio directory is chosen with a
 * folder picker that browses the server's audio root. Without it the
 * directory is typed, which keeps the component usable on its own.
 */
export default function LocalStorageCreate({
  onStorageChange,
  browseDirectories,
  completeDirectories,
}: {
  onStorageChange: () => void;
  browseDirectories?: (path: string) => Promise<DatasetDirectoryBrowse>;
  completeDirectories?: (path: string) => Promise<DatasetDirectory[]>;
}) {
  const { control, register, getFieldState } =
    useFormContext<DatasetCreateFormValues>();
  const error = getFieldState("storage.config.audioDir").error?.message;

  if (browseDirectories) {
    return (
      <Group
        name="audioDir"
        label="Audio Directory"
        help="Pick the folder where the dataset recordings reside."
        error={error}
      >
        <Controller
          control={control}
          name="storage.config.audioDir"
          defaultValue=""
          rules={{ required: "Audio directory is required" }}
          render={({ field }) => (
            <FolderPicker
              value={field.value}
              onChange={(path) => {
                onStorageChange();
                field.onChange(path);
              }}
              browseDirectories={browseDirectories}
              completeDirectories={completeDirectories}
            />
          )}
        />
      </Group>
    );
  }

  const audioDirField = register("storage.config.audioDir", {
    value: "",
    required: "Audio directory is required",
  });

  return (
    <Group
      name="audioDir"
      label="Audio Directory"
      help="Provide the path to the folder where the dataset recordings reside."
      error={error}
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
