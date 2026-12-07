import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { FormProvider, useForm } from "react-hook-form";
import { fn } from "storybook/test";

import type { DatasetCreateFormValues } from "@/lib/components/datasets/datasetCreateForm";

import S3StorageCreate from "./S3StorageCreate";
import {
  createS3AuthenticationFormValues,
  type S3AuthMethod,
} from "./s3StorageForm";

type S3StorageStoryProps = {
  initialAuthMethod?: S3AuthMethod;
};

function S3StorageStory({
  initialAuthMethod = "accessKeys",
}: S3StorageStoryProps) {
  const methods = useForm<DatasetCreateFormValues>({
    defaultValues: {
      name: "",
      description: "",
      storage: {
        type: "s3",
        config: {
          bucket: "field-recordings",
          prefix: "wetlands/2026",
          endpointUrl: "",
          region: "us-east-1",
        },
        authentication: createS3AuthenticationFormValues(initialAuthMethod),
      },
    },
  });

  return (
    <FormProvider {...methods}>
      <S3StorageCreate
        initialAuthMethod={initialAuthMethod}
        onStorageChange={fn()}
      />
    </FormProvider>
  );
}

const meta: Meta<typeof S3StorageStory> = {
  title: "Dataset/Storage/S3 create form",
  component: S3StorageStory,
  argTypes: {
    initialAuthMethod: {
      control: "radio",
      options: ["accessKeys", "profile", "ambient"],
    },
  },
};

export default meta;
type Story = StoryObj<typeof S3StorageStory>;

export const AccessKeys: Story = { args: { initialAuthMethod: "accessKeys" } };
export const Profile: Story = { args: { initialAuthMethod: "profile" } };
export const Ambient: Story = { args: { initialAuthMethod: "ambient" } };
