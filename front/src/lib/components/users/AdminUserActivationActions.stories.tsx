import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import AdminUserActivationActions from "./AdminUserActivationActions";

const meta: Meta<typeof AdminUserActivationActions> = {
  title: "Admin/UserActivationActions",
  component: AdminUserActivationActions,
  args: {
    onSetActive: fn(),
  },
};

export default meta;

type Story = StoryObj<typeof AdminUserActivationActions>;

export const ActiveUser: Story = {
  args: {
    user: {
      id: "00000000-0000-4000-8000-000000000001",
      username: "field_researcher",
      email: "researcher@example.org",
      name: "Field Researcher",
      is_active: true,
      is_superuser: false,
    },
  },
};

export const InactiveAdministrator: Story = {
  args: {
    user: {
      id: "00000000-0000-4000-8000-000000000002",
      username: "inactive_admin",
      email: "admin@example.org",
      name: "Instance Administrator",
      is_active: false,
      is_superuser: true,
    },
  },
};
