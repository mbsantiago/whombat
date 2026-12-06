import { fireEvent, render, screen } from "@testing-library/react";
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
        onReplacePassword={async () => {}}
      />,
    );

    expect(screen.getByText("field_researcher")).toBeTruthy();
    expect(screen.getByText("Field Researcher")).toBeTruthy();
    expect(screen.getByText("researcher@example.org")).toBeTruthy();
    expect(screen.getByText("User")).toBeTruthy();
    expect(screen.getByText("Administrator")).toBeTruthy();
    expect(screen.getByText("Active")).toBeTruthy();
    expect(screen.getByText("Inactive")).toBeTruthy();
  });

  it("reports typed search text to the page", () => {
    const onSearchChange = vi.fn();
    render(
      <AdminUserList
        users={users}
        search=""
        onSearchChange={onSearchChange}
        onReplacePassword={async () => {}}
      />,
    );

    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "forest" },
    });

    expect(onSearchChange).toHaveBeenCalledWith("forest");
  });
});
