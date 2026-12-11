import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import Loading from "./Loading";

const meta: Meta<typeof Loading> = {
  title: "UI/Loading",
  component: Loading,
  decorators: [
    (Story) => (
      <div className="p-8 w-96 rounded-md border">
        <Story />
      </div>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof Loading>;

export const Default: Story = {};

export const WithText: Story = { args: { text: "Loading accounts..." } };

export const Small: Story = { args: { className: "w-5 h-5" } };
