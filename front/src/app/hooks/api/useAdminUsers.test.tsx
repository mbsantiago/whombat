import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

const { create, replacePassword } = vi.hoisted(() => ({
  create: vi.fn(),
  replacePassword: vi.fn(),
}));

vi.mock("@/app/api", () => ({
  default: { adminUsers: { create, replacePassword } },
}));

import {
  useCreateAdminUser,
  useReplaceAdminUserPassword,
} from "./useAdminUsers";

const createdUser = {
  id: "00000000-0000-4000-8000-000000000001",
  username: "new_user",
  email: "new@example.org",
  name: "New User",
  is_active: true,
  is_superuser: false,
};

const createInput = {
  username: "new_user",
  name: "New User",
  email: "new@example.org",
  password: "Password123",
  password_confirm: "Password123",
};

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

afterEach(() => vi.clearAllMocks());

describe("admin user mutation hooks", () => {
  it("invalidates account lists after creating an account", async () => {
    const client = new QueryClient();
    const invalidateQueries = vi.spyOn(client, "invalidateQueries");
    create.mockResolvedValue(createdUser);
    const { result } = renderHook(() => useCreateAdminUser(), {
      wrapper: wrapperFor(client),
    });

    await result.current.submit(createInput);

    expect(create).toHaveBeenCalledWith(createInput);
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: ["admin-users"],
    });
  });

  it("returns a helpful message for duplicate account errors", async () => {
    const client = new QueryClient();
    create.mockRejectedValue(
      Object.assign(new Error("Conflict"), {
        isAxiosError: true,
        response: { status: 409 },
      }),
    );
    const { result } = renderHook(() => useCreateAdminUser(), {
      wrapper: wrapperFor(client),
    });

    await act(async () => {
      await expect(result.current.submit(createInput)).rejects.toThrow(
        "Conflict",
      );
    });

    await waitFor(() => {
      expect(result.current.errorMessage).toBe(
        "An account with that username or email already exists. Choose different values.",
      );
    });
  });

  it("invalidates account lists after replacing a password", async () => {
    const client = new QueryClient();
    const invalidateQueries = vi.spyOn(client, "invalidateQueries");
    replacePassword.mockResolvedValue(createdUser);
    const { result } = renderHook(() => useReplaceAdminUserPassword(), {
      wrapper: wrapperFor(client),
    });

    await result.current.submit(createdUser.id, "Password123");

    expect(replacePassword).toHaveBeenCalledWith(createdUser.id, {
      password: "Password123",
    });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: ["admin-users"],
    });
  });
});
