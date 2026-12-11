import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import AdminUserList from "./AdminUserList";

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
    email: null,
    name: null,
    is_active: false,
    is_superuser: true,
  },
];

describe("AdminUserList", () => {
  it("shows account identity, role, and active status", () => {
    render(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={vi.fn()}
        showInactiveUsers
        onShowInactiveChange={vi.fn()}
        currentAdminId="00000000-0000-4000-8000-000000000010"
        onReplacePassword={async () => {}}
        onSetActive={async () => {}}
        onSetAdministrator={async () => {}}
      />,
    );

    expect(screen.getByText("field_researcher")).toBeTruthy();
    expect(screen.getByText("Field Researcher")).toBeTruthy();
    expect(screen.getByText("researcher@example.org")).toBeTruthy();
    expect(screen.getByText("User")).toBeTruthy();
    expect(screen.getByText("Administrator")).toBeTruthy();
    expect(screen.getByText("Active")).toBeTruthy();
    expect(screen.getByText("Inactive")).toBeTruthy();

    const activeUserRow = screen.getByRole("row", { name: /field_researcher/ });
    const roleCell = within(activeUserRow).getByRole("cell", { name: /User/ });
    const statusCell = within(activeUserRow).getByRole("cell", {
      name: /Active/,
    });
    expect(
      within(roleCell).getByRole("button", {
        name: "Administrator status: User",
      }),
    ).toBeTruthy();
    expect(
      within(statusCell).getByRole("button", {
        name: "Account status: Active",
      }),
    ).toBeTruthy();
  });

  it("shows inactive accounts when the visibility toggle is enabled", () => {
    const onShowInactiveChange = vi.fn();
    const { rerender } = render(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={vi.fn()}
        showInactiveUsers={false}
        onShowInactiveChange={onShowInactiveChange}
        currentAdminId="00000000-0000-4000-8000-000000000010"
        onReplacePassword={async () => {}}
        onSetActive={async () => {}}
        onSetAdministrator={async () => {}}
      />,
    );

    expect(screen.queryByText("inactive_admin")).toBeNull();
    fireEvent.click(
      screen.getByRole("button", { name: "Show inactive users" }),
    );
    expect(onShowInactiveChange).toHaveBeenCalledWith(true);

    rerender(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={vi.fn()}
        showInactiveUsers
        onShowInactiveChange={onShowInactiveChange}
        currentAdminId="00000000-0000-4000-8000-000000000010"
        onReplacePassword={async () => {}}
        onSetActive={async () => {}}
        onSetAdministrator={async () => {}}
      />,
    );

    expect(screen.getByText("inactive_admin")).toBeTruthy();
  });

  it("reports typed search text to the page", () => {
    const onSearchChange = vi.fn();
    render(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={onSearchChange}
        showInactiveUsers={false}
        onShowInactiveChange={vi.fn()}
        currentAdminId="00000000-0000-4000-8000-000000000010"
        onReplacePassword={async () => {}}
        onSetActive={async () => {}}
        onSetAdministrator={async () => {}}
      />,
    );

    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "forest" },
    });

    expect(onSearchChange).toHaveBeenCalledWith("forest");
  });

  it("labels every field so rows can be read as cards on small screens", () => {
    render(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={vi.fn()}
        showInactiveUsers
        onShowInactiveChange={vi.fn()}
        currentAdminId="00000000-0000-4000-8000-000000000010"
        onReplacePassword={async () => {}}
        onSetActive={async () => {}}
        onSetAdministrator={async () => {}}
      />,
    );

    const row = screen.getByRole("row", { name: /field_researcher/ });
    const cells = within(row).getAllByRole("cell");

    expect(cells.map((cell) => cell.firstElementChild?.textContent)).toEqual([
      "Username",
      "Name",
      "Email",
      "Role",
      "Status",
      "Actions",
    ]);
  });
});
