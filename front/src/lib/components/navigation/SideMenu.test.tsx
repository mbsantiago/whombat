import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import type { User } from "@/lib/types";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));

const { logout } = vi.hoisted(() => ({ logout: vi.fn() }));
vi.mock("@/app/hooks/api/useActiveUser", () => ({
  default: () => ({ logout: { mutate: logout } }),
}));

import { SideMenu } from "./SideMenu";

const baseUser: User = {
  id: "00000000-0000-4000-8000-000000000001",
  username: "annotator",
  email: "annotator@example.org",
};

describe("SideMenu admin navigation", () => {
  it("shows the admin link to administrators", () => {
    render(
      <SideMenu user={{ ...baseUser, is_superuser: true, is_active: true }} />,
    );

    expect(
      screen.getByRole("link", { name: "Admin" }).getAttribute("href"),
    ).toBe("/admin");
  });

  it("places the admin link with home and logout controls", () => {
    render(
      <SideMenu user={{ ...baseUser, is_superuser: true, is_active: true }} />,
    );

    const home = screen.getByRole("link", { name: "Home" });
    const admin = screen.getByRole("link", { name: "Admin" });
    const logout = screen.getByRole("button");

    expect(
      home.compareDocumentPosition(admin) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      admin.compareDocumentPosition(logout) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("hides the admin link from regular users", () => {
    render(
      <SideMenu user={{ ...baseUser, is_superuser: false, is_active: true }} />,
    );

    expect(screen.queryByRole("link", { name: "Admin" })).toBeNull();
  });
});
