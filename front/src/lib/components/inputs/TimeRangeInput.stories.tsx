import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import TimeRangeInput, { type TimeRangeValue } from "./TimeRangeInput";

const meta: Meta<typeof TimeRangeInput> = {
  title: "Inputs/TimeRangeInput",
  component: TimeRangeInput,
  render: (args) => {
    const [value, setValue] = useState<TimeRangeValue>(args.value);
    return <TimeRangeInput {...args} value={value} onChange={setValue} />;
  },
};

export default meta;

type Story = StoryObj<typeof TimeRangeInput>;

export const Empty: Story = { args: { value: {} } };

export const Daytime: Story = {
  args: { value: { from: "06:00:00", to: "18:00:00" } },
};

export const WrapsPastMidnight: Story = {
  args: { value: { from: "22:00:00", to: "04:00:00" } },
};

export const Disabled: Story = {
  args: { value: { from: "06:00:00", to: "18:00:00" }, isDisabled: true },
};
