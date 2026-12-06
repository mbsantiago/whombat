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
});
