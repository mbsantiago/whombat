import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

import UserContext from "@/app/contexts/user";
import type { AdminUser, User } from "@/lib/types";

const { listUsers, createAdminUser, replaceAdminUserPassword } = vi.hoisted(
  () => ({
    listUsers: vi.fn(),
    createAdminUser: vi.fn(),
    replaceAdminUserPassword: vi.fn(),
  }),
);

vi.mock("@/app/api", () => ({
  default: {
    adminUsers: {
      list: listUsers,
      create: createAdminUser,
      replacePassword: replaceAdminUserPassword,
    },
  },
}));

import Page from "@/app/(base)/admin/page";

const adminUser: User = {
  id: "00000000-0000-4000-8000-000000000010",
  username: "admin",
  email: "admin@example.org",
  is_active: true,
  is_superuser: true,
};

const regularUser: User = {
  ...adminUser,
  username: "annotator",
  is_superuser: false,
};

const listedUsers: AdminUser[] = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    username: "field_researcher",
    email: "researcher@example.org",
    name: "Field Researcher",
    is_active: true,
    is_superuser: false,
  },
];

function fillCreateForm(dialog: HTMLElement) {
  const fields = {
    Username: "new_account",
    Name: "New Account",
    Email: "new@example.org",
    Password: "Password123",
    "Confirm password": "Password123",
  };

  for (const [label, value] of Object.entries(fields)) {
    fireEvent.change(within(dialog).getByLabelText(label), {
      target: { value },
    });
  }
}

function renderPage(user: User) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      <UserContext.Provider value={user}>{children}</UserContext.Provider>
    </QueryClientProvider>
  );
  render(<Page />, { wrapper });
}

afterEach(() => vi.clearAllMocks());

describe("admin page", () => {
  it("denies access to signed-in non-admins without requesting accounts", () => {
    renderPage(regularUser);

    expect(screen.getByRole("heading", { name: "Access denied" })).toBeTruthy();
    expect(listUsers).not.toHaveBeenCalled();
  });

  it("debounces typed search terms before requesting accounts", async () => {
    listUsers.mockResolvedValue(listedUsers);
    renderPage(adminUser);

    expect(await screen.findByText("field_researcher")).toBeTruthy();
    const search = screen.getByRole("searchbox");
    fireEvent.change(search, { target: { value: "f" } });
    fireEvent.change(search, { target: { value: "field" } });

    expect(listUsers).toHaveBeenCalledTimes(1);

    await waitFor(
      () => {
        expect(listUsers).toHaveBeenLastCalledWith({ search: "field" });
      },
      { timeout: 1500 },
    );
    expect(listUsers).toHaveBeenCalledTimes(2);
  });

  it("creates an account and refreshes the list", async () => {
    const newUser: AdminUser = {
      ...listedUsers[0],
      id: "00000000-0000-4000-8000-000000000002",
      username: "new_account",
      email: "new@example.org",
      name: "New Account",
    };
    listUsers
      .mockResolvedValueOnce(listedUsers)
      .mockResolvedValue([...listedUsers, newUser]);
    createAdminUser.mockResolvedValue(newUser);
    renderPage(adminUser);

    expect(await screen.findByText("field_researcher")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    const dialog = await screen.findByRole("dialog");
    fillCreateForm(dialog);
    expect(within(dialog).getByLabelText("Password").getAttribute("type")).toBe(
      "password",
    );
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );

    await waitFor(() => {
      expect(createAdminUser).toHaveBeenCalledWith({
        username: "new_account",
        name: "New Account",
        email: "new@example.org",
        password: "Password123",
        password_confirm: "Password123",
      });
    });
    expect(await screen.findByText("new_account")).toBeTruthy();
  });

  it("clears passwords after successful account creation", async () => {
    const newUser = { ...listedUsers[0], username: "new_account" };
    listUsers.mockResolvedValue(listedUsers);
    createAdminUser.mockResolvedValue(newUser);
    renderPage(adminUser);

    fireEvent.click(
      await screen.findByRole("button", { name: "Create account" }),
    );
    const dialog = await screen.findByRole("dialog");
    fillCreateForm(dialog);
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );

    await waitFor(() => expect(createAdminUser).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    const reopenedDialog = await screen.findByRole("dialog");
    expect(
      (within(reopenedDialog).getByLabelText("Password") as HTMLInputElement)
        .value,
    ).toBe("");
    expect(
      (
        within(reopenedDialog).getByLabelText(
          "Confirm password",
        ) as HTMLInputElement
      ).value,
    ).toBe("");
  });

  it("shows duplicate account errors clearly", async () => {
    listUsers.mockResolvedValue(listedUsers);
    createAdminUser.mockRejectedValue(
      Object.assign(new Error("Conflict"), {
        isAxiosError: true,
        response: { status: 409 },
      }),
    );
    renderPage(adminUser);

    fireEvent.click(
      await screen.findByRole("button", { name: "Create account" }),
    );
    const dialog = await screen.findByRole("dialog");
    fillCreateForm(dialog);
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );

    expect(
      await within(dialog).findByText(
        "An account with that username or email already exists. Choose different values.",
      ),
    ).toBeTruthy();
  });

  it("rejects a weak password before creating an account", async () => {
    listUsers.mockResolvedValue(listedUsers);
    renderPage(adminUser);

    fireEvent.click(
      await screen.findByRole("button", { name: "Create account" }),
    );
    const dialog = await screen.findByRole("dialog");
    fillCreateForm(dialog);
    fireEvent.change(within(dialog).getByLabelText("Password"), {
      target: { value: "weak" },
    });
    fireEvent.change(within(dialog).getByLabelText("Confirm password"), {
      target: { value: "weak" },
    });
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );

    expect(
      await within(dialog).findByText("Use at least 8 characters."),
    ).toBeTruthy();
    expect(createAdminUser).not.toHaveBeenCalled();
  });

  it("rejects a mismatched password confirmation", async () => {
    listUsers.mockResolvedValue(listedUsers);
    renderPage(adminUser);

    fireEvent.click(
      await screen.findByRole("button", { name: "Create account" }),
    );
    const dialog = await screen.findByRole("dialog");
    fillCreateForm(dialog);
    fireEvent.change(within(dialog).getByLabelText("Confirm password"), {
      target: { value: "Different123" },
    });
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );

    expect(
      await within(dialog).findByText("Passwords do not match."),
    ).toBeTruthy();
    expect(createAdminUser).not.toHaveBeenCalled();
  });

  it("replaces an administrator password with confirmation", async () => {
    const adminTarget = { ...listedUsers[0], is_superuser: true };
    listUsers.mockResolvedValue([adminTarget]);
    replaceAdminUserPassword.mockResolvedValue(adminTarget);
    renderPage(adminUser);

    expect(await screen.findByText("field_researcher")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    const dialog = await screen.findByRole("dialog");
    expect(
      within(dialog).getByLabelText("New password").getAttribute("type"),
    ).toBe("password");
    fireEvent.change(within(dialog).getByLabelText("New password"), {
      target: { value: "Replacement123" },
    });
    fireEvent.change(within(dialog).getByLabelText("Confirm new password"), {
      target: { value: "Replacement123" },
    });
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Replace password" }),
    );

    await waitFor(() => {
      expect(replaceAdminUserPassword).toHaveBeenCalledWith(adminTarget.id, {
        password: "Replacement123",
      });
    });
    expect(
      await within(dialog).findByText(
        "Password replaced. Share it privately and ask the user to change it.",
      ),
    ).toBeTruthy();
    expect(within(dialog).queryByLabelText("New password")).toBeNull();
  });

  it("keeps the previous results visible while a search is loading", async () => {
    let finishSearch!: (users: AdminUser[]) => void;
    const searchResults = new Promise<AdminUser[]>((resolve) => {
      finishSearch = resolve;
    });
    listUsers.mockImplementation(({ search }: { search: string }) =>
      search ? searchResults : Promise.resolve(listedUsers),
    );
    renderPage(adminUser);

    expect(await screen.findByText("field_researcher")).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "forest" },
    });

    await waitFor(() => {
      expect(listUsers).toHaveBeenLastCalledWith({ search: "forest" });
    });
    expect(screen.getByText("field_researcher")).toBeTruthy();
    const searchControl = screen.getByRole("searchbox").parentElement;
    expect(searchControl).not.toBeNull();
    expect(within(searchControl!).getByRole("status").textContent).toContain(
      "Loading...",
    );
    expect(screen.queryByText("Updating user accounts…")).toBeNull();

    finishSearch([
      {
        ...listedUsers[0],
        id: "00000000-0000-4000-8000-000000000003",
        username: "forest_researcher",
      },
    ]);

    expect(await screen.findByText("forest_researcher")).toBeTruthy();
  });
});
