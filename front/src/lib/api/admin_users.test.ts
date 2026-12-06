import type { AxiosInstance } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import { registerAdminUsersAPI } from "./admin_users";

const user = {
  id: "00000000-0000-4000-8000-000000000001",
  username: "field_researcher",
  email: "researcher@example.org",
  name: "Field Researcher",
  is_active: true,
  is_superuser: false,
};

describe("admin users API", () => {
  it("searches accounts through the protected list endpoint", async () => {
    const get = vi.fn().mockResolvedValue({ data: [user] });
    const api = registerAdminUsersAPI({ get } as unknown as AxiosInstance);

    await expect(api.list({ search: "field" })).resolves.toEqual([user]);
    expect(get).toHaveBeenCalledWith("/api/v1/admin/users/", {
      params: { search: "field" },
    });
  });

  it("validates account status fields in the response", async () => {
    const get = vi
      .fn()
      .mockResolvedValue({ data: [{ ...user, is_active: "active" }] });
    const api = registerAdminUsersAPI({ get } as unknown as AxiosInstance);

    await expect(api.list({})).rejects.toThrow();
  });

  it("creates an account through the protected admin endpoint", async () => {
    const post = vi.fn().mockResolvedValue({ data: user });
    const api = registerAdminUsersAPI({ post } as unknown as AxiosInstance);
    const account = {
      username: "field_researcher",
      name: "Field Researcher",
      email: "researcher@example.org",
      password: "Password123",
      password_confirm: "Password123",
    };

    await expect(api.create(account)).resolves.toEqual(user);
    expect(post).toHaveBeenCalledWith("/api/v1/admin/users/", account);
  });

  it("replaces an account password through the protected admin endpoint", async () => {
    const put = vi.fn().mockResolvedValue({ data: user });
    const api = registerAdminUsersAPI({ put } as unknown as AxiosInstance);

    await expect(
      api.replacePassword(user.id, { password: "Password123" }),
    ).resolves.toEqual(user);
    expect(put).toHaveBeenCalledWith(
      `/api/v1/admin/users/${user.id}/password`,
      { password: "Password123" },
    );
  });

  it("updates account activity through the protected admin endpoint", async () => {
    const updatedUser = { ...user, is_active: false };
    const patch = vi.fn().mockResolvedValue({ data: updatedUser });
    const api = registerAdminUsersAPI({ patch } as unknown as AxiosInstance);

    await expect(api.setStatus(user.id, { is_active: false })).resolves.toEqual(
      updatedUser,
    );
    expect(patch).toHaveBeenCalledWith(
      `/api/v1/admin/users/${user.id}/status`,
      { is_active: false },
    );
  });

  it("updates administrator status through the protected admin endpoint", async () => {
    const updatedUser = { ...user, is_superuser: true };
    const patch = vi.fn().mockResolvedValue({ data: updatedUser });
    const api = registerAdminUsersAPI({ patch } as unknown as AxiosInstance);

    await expect(
      api.setAdministrator(user.id, { is_superuser: true }),
    ).resolves.toEqual(updatedUser);
    expect(patch).toHaveBeenCalledWith(
      `/api/v1/admin/users/${user.id}/administrator`,
      { is_superuser: true },
    );
  });
});
