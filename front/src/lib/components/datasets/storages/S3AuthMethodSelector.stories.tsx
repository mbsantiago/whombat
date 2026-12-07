import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import S3AuthMethodSelector from "./S3AuthMethodSelector";

const meta: Meta<typeof S3AuthMethodSelector> = {
  title: "Dataset/S3 authentication selector",
  component: S3AuthMethodSelector,
  args: { onChange: fn() },
};

export default meta;
type Story = StoryObj<typeof S3AuthMethodSelector>;

export const AccessKeysSelected: Story = { args: { value: "accessKeys" } };
export const ProfileSelected: Story = { args: { value: "profile" } };
export const AmbientSelected: Story = { args: { value: "ambient" } };
