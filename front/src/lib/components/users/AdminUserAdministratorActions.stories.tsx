import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import AdminUserAdministratorActions from "./AdminUserAdministratorActions";

const meta: Meta<typeof AdminUserAdministratorActions> = {
  title: "Admin/UserAdministratorActions",
  component: AdminUserAdministratorActions,
  args: {
    currentAdminId: "00000000-0000-4000-8000-000000000010",
    onSetAdministrator: fn(),
  },
};

export default meta;

type Story = StoryObj<typeof AdminUserAdministratorActions>;

export const PromotableUser: Story = {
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

export const CurrentAdministrator: Story = {
  args: {
    user: {
      id: "00000000-0000-4000-8000-000000000010",
      username: "admin",
      email: "admin@example.org",
      name: "Instance Administrator",
      is_active: true,
      is_superuser: true,
    },
  },
};
