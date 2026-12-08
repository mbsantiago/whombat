import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { FormProvider, useForm } from "react-hook-form";
import { fn } from "storybook/test";

import type { DatasetCreateFormValues } from "@/lib/components/datasets/datasetCreateForm";

import LocalStorageCreate from "./LocalStorageCreate";

function LocalStorageStory() {
  const methods = useForm<DatasetCreateFormValues>({
    defaultValues: {
      name: "",
      description: "",
      storage: {
        type: "local",
        config: { audioDir: "/data/recordings" },
      },
    },
  });

  return (
    <FormProvider {...methods}>
      <LocalStorageCreate onStorageChange={fn()} />
    </FormProvider>
  );
}

const meta: Meta<typeof LocalStorageStory> = {
  title: "Dataset/Storage/Local create form",
  component: LocalStorageStory,
};

export default meta;
type Story = StoryObj<typeof LocalStorageStory>;

export const Default: Story = {};
