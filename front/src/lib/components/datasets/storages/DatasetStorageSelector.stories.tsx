import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import DatasetStorageSelector from "./DatasetStorageSelector";

const meta: Meta<typeof DatasetStorageSelector> = {
  title: "Dataset/Storage selector",
  component: DatasetStorageSelector,
  args: { onChange: fn() },
};

export default meta;
type Story = StoryObj<typeof DatasetStorageSelector>;

export const LocalSelected: Story = { args: { value: "local" } };
export const S3Selected: Story = { args: { value: "s3" } };
