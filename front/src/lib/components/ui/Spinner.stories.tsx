import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import Spinner from "./Spinner";

const meta: Meta<typeof Spinner> = {
  title: "UI/Spinner",
  component: Spinner,
  parameters: { layout: "centered" },
};

export default meta;

type Story = StoryObj<typeof Spinner>;

export const Primary: Story = { args: { variant: "primary" } };

export const Secondary: Story = { args: { variant: "secondary" } };

export const Small: Story = { args: { className: "w-4 h-4" } };
