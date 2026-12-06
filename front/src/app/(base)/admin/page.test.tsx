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

const { listUsers } = vi.hoisted(() => ({ listUsers: vi.fn() }));

vi.mock("@/app/api", () => ({
  default: { adminUsers: { list: listUsers } },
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
