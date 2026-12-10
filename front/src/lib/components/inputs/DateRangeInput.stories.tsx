import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import DateRangeInput, { type DateRangeValue } from "./DateRangeInput";

const meta: Meta<typeof DateRangeInput> = {
  title: "Inputs/DateRangeInput",
  component: DateRangeInput,
  render: (args) => {
    const [value, setValue] = useState<DateRangeValue>(args.value);
    return <DateRangeInput {...args} value={value} onChange={setValue} />;
  },
};

export default meta;

type Story = StoryObj<typeof DateRangeInput>;

export const Empty: Story = { args: { value: {} } };

export const FullRange: Story = {
  args: { value: { from: "2024-10-01", to: "2024-10-31" } },
};

export const OnlyAnEnd: Story = { args: { value: { to: "2024-10-01" } } };

export const Disabled: Story = {
  args: { value: { from: "2024-10-01", to: "2024-10-31" }, isDisabled: true },
};
