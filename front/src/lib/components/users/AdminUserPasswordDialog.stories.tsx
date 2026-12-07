import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import AdminUserPasswordDialog from "./AdminUserPasswordDialog";

const meta: Meta<typeof AdminUserPasswordDialog> = {
  title: "Admin/PasswordDialog",
  component: AdminUserPasswordDialog,
  args: {
    user: {
      id: "00000000-0000-4000-8000-000000000001",
      username: "field_researcher",
    },
    onReplacePassword: fn(),
  },
};

export default meta;

type Story = StoryObj<typeof AdminUserPasswordDialog>;

export const Closed: Story = {};

export const Open: Story = {
  args: { open: true },
};

export const WithError: Story = {
  args: {
    open: true,
    errorMessage: "Could not replace the password. Try again.",
  },
};
