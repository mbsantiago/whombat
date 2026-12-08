import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import CardOptions from "./CardOptions";

const OPTIONS = [
  {
    value: "local",
    label: "Local",
    description: "Use recordings from a folder on this computer.",
  },
  {
    value: "s3",
    label: "S3",
    description: "Read recordings from an S3-compatible bucket.",
  },
] as const;

function CardOptionsExample() {
  const [value, setValue] =
    useState<(typeof OPTIONS)[number]["value"]>("local");

  return (
    <CardOptions
      legend="Storage backend"
      name="storage-options-story"
      options={OPTIONS}
      value={value}
      onChange={setValue}
      columns={2}
    />
  );
}

const meta: Meta<typeof CardOptionsExample> = {
  title: "Inputs/CardOptions",
  component: CardOptionsExample,
};

export default meta;
type Story = StoryObj<typeof CardOptionsExample>;

export const Default: Story = {};
