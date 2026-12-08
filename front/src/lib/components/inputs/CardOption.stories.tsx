import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import CardOption from "./CardOption";

function CardOptionExample() {
  const [selected, setSelected] = useState("s3");
  const option = {
    value: "s3",
    label: "S3",
    description: "Read recordings from an S3-compatible bucket.",
  } as const;

  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-stone-700 dark:text-stone-200">
        Storage backend
      </legend>
      <CardOption
        name="storage-option-story"
        option={option}
        selected={selected === option.value}
        onChange={setSelected}
      />
    </fieldset>
  );
}

const meta: Meta<typeof CardOptionExample> = {
  title: "Inputs/CardOption",
  component: CardOptionExample,
};

export default meta;
type Story = StoryObj<typeof CardOptionExample>;

export const Default: Story = {};
