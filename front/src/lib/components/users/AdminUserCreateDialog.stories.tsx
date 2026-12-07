import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import AdminUserCreateDialog from "./AdminUserCreateDialog";

const meta: Meta<typeof AdminUserCreateDialog> = {
  title: "Admin/CreateUserDialog",
  component: AdminUserCreateDialog,
  args: {
    onCreate: fn(),
  },
};

export default meta;

type Story = StoryObj<typeof AdminUserCreateDialog>;

export const Closed: Story = {};

export const Open: Story = {
  args: { open: true },
};

export const WithError: Story = {
  args: {
    open: true,
    errorMessage: "An account with that username or email already exists.",
  },
};
