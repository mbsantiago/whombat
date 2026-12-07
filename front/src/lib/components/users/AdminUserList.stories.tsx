import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import Button from "@/lib/components/ui/Button";

import AdminUserList from "./AdminUserList";

const meta: Meta<typeof AdminUserList> = {
  title: "Admin/UserList",
  component: AdminUserList,
  render: (args) => (
    <AdminUserList
      {...args}
      createAccountAction={<Button onClick={fn()}>Create account</Button>}
    />
  ),
  args: {
    search: "",
    onSearchChange: fn(),
    showInactiveUsers: false,
    onShowInactiveChange: fn(),
    currentAdminId: "00000000-0000-4000-8000-000000000010",
    onReplacePassword: async () => {},
    onSetActive: async () => {},
    onSetAdministrator: async () => {},
  },
};

export default meta;

type Story = StoryObj<typeof AdminUserList>;

const users = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    username: "field_researcher",
    email: "researcher@example.org",
    name: "Field Researcher",
    is_active: true,
    is_superuser: false,
  },
  {
    id: "00000000-0000-4000-8000-000000000002",
    username: "inactive_admin",
    email: "admin@example.org",
    name: "Instance Administrator",
    is_active: false,
    is_superuser: true,
  },
];

export const WithAccounts: Story = {
  args: { users, showInactiveUsers: true },
};

export const UpdatingResults: Story = {
  args: { users, isFetching: true },
};

export const NoAccounts: Story = {
  args: { users: [] },
};

export const NoMatches: Story = {
  args: { users: [], search: "missing" },
};
