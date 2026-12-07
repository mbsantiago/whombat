import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

const { create, replacePassword, setStatus, setAdministrator } = vi.hoisted(
  () => ({
    create: vi.fn(),
    replacePassword: vi.fn(),
    setStatus: vi.fn(),
    setAdministrator: vi.fn(),
  }),
);

vi.mock("@/app/api", () => ({
  default: {
    adminUsers: { create, replacePassword, setStatus, setAdministrator },
  },
}));

import {
  useCreateAdminUser,
  useReplaceAdminUserPassword,
  useSetAdminUserAdministrator,
  useSetAdminUserStatus,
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

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });

  return { promise, resolve, reject };
}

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

  it("ignores errors from operations dismissed by a reset", async () => {
    const client = new QueryClient();
    const firstRequest = deferred<typeof createdUser>();
    const secondRequest = deferred<typeof createdUser>();
    replacePassword
      .mockReturnValueOnce(firstRequest.promise)
      .mockReturnValueOnce(secondRequest.promise);
    const { result } = renderHook(() => useReplaceAdminUserPassword(), {
      wrapper: wrapperFor(client),
    });

    let firstSubmission!: Promise<void>;
    act(() => {
      firstSubmission = result.current.submit(createdUser.id, "First123");
    });
    await waitFor(() => expect(replacePassword).toHaveBeenCalledTimes(1));

    act(() => result.current.reset());

    let secondSubmission!: Promise<void>;
    act(() => {
      secondSubmission = result.current.submit(createdUser.id, "Second123");
    });
    await waitFor(() => expect(replacePassword).toHaveBeenCalledTimes(2));

    const firstError = new Error("First request failed");
    await act(async () => {
      firstRequest.reject(firstError);
      await expect(firstSubmission).rejects.toBe(firstError);
    });

    expect(result.current.errorMessage).toBeUndefined();
    expect(result.current.isPending).toBe(true);

    await act(async () => {
      secondRequest.resolve(createdUser);
      await secondSubmission;
    });

    await waitFor(() => expect(result.current.isPending).toBe(false));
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

  it("updates account status and invalidates account lists", async () => {
    const client = new QueryClient();
    const invalidateQueries = vi.spyOn(client, "invalidateQueries");
    setStatus.mockResolvedValue({ ...createdUser, is_active: false });
    const { result } = renderHook(() => useSetAdminUserStatus(), {
      wrapper: wrapperFor(client),
    });

    await result.current.submit(createdUser.id, false);

    expect(setStatus).toHaveBeenCalledWith(createdUser.id, {
      is_active: false,
    });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: ["admin-users"],
    });
  });

  it("refreshes the current user after changing administrator status", async () => {
    const client = new QueryClient();
    const invalidateQueries = vi.spyOn(client, "invalidateQueries");
    setAdministrator.mockResolvedValue({
      ...createdUser,
      is_superuser: false,
    });
    const { result } = renderHook(() => useSetAdminUserAdministrator(), {
      wrapper: wrapperFor(client),
    });

    await result.current.submit(createdUser.id, false);

    expect(setAdministrator).toHaveBeenCalledWith(createdUser.id, {
      is_superuser: false,
    });
    expect(invalidateQueries).toHaveBeenCalledWith({ queryKey: ["me"] });
  });

  it("explains when self-demotion is blocked to protect the last admin", async () => {
    const client = new QueryClient();
    setAdministrator.mockRejectedValue(
      Object.assign(new Error("Conflict"), {
        isAxiosError: true,
        response: {
          status: 409,
          data: {
            detail:
              "The installation must have at least one active administrator.",
          },
        },
      }),
    );
    const { result } = renderHook(() => useSetAdminUserAdministrator(), {
      wrapper: wrapperFor(client),
    });

    await act(async () => {
      await expect(
        result.current.submit(createdUser.id, false),
      ).rejects.toThrow("Conflict");
    });

    await waitFor(() => {
      expect(result.current.errorMessage).toBe(
        "The installation must have at least one active administrator.",
      );
    });
  });
});
