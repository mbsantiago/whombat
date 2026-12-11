import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import WhombatLoader from "./WhombatLoader";

const meta: Meta<typeof WhombatLoader> = {
  title: "UI/WhombatLoader",
  component: WhombatLoader,
  parameters: { layout: "centered" },
};

export default meta;

type Story = StoryObj<typeof WhombatLoader>;

export const Default: Story = {};

export const Small: Story = { args: { className: "w-20" } };

export const Large: Story = { args: { className: "w-64" } };

export const LightTheme: Story = {
  args: { theme: "light" },
  decorators: [
    (Story) => (
      <div className="p-12 rounded-lg bg-white">
        <Story />
      </div>
    ),
  ],
};

export const DarkTheme: Story = {
  args: { theme: "dark" },
  decorators: [
    (Story) => (
      <div className="p-12 rounded-lg bg-stone-900">
        <Story />
      </div>
    ),
  ],
};
