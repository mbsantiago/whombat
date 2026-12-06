import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import AccessDenied from "./AccessDenied";

const meta: Meta<typeof AccessDenied> = {
  title: "UI/AccessDenied",
  component: AccessDenied,
  args: {
    message: "You need administrator access to view user accounts.",
  },
};

export default meta;

type Story = StoryObj<typeof AccessDenied>;

export const Default: Story = {};
