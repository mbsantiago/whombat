import type { AxiosInstance } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import { registerAuthAPI } from "./auth";

const account = {
  id: "00000000-0000-4000-8000-000000000001",
  username: "first_user",
  email: "first@example.org",
  name: "First User",
};

const createInput = {
  username: account.username,
  email: account.email,
  name: account.name,
  password: "Password123",
  password_confirm: "Password123",
};

describe("authentication API", () => {
  it("omits password confirmation when registering an account", async () => {
    const post = vi.fn().mockResolvedValue({ data: account });
    const api = registerAuthAPI({ post } as unknown as AxiosInstance);

    await expect(api.register(createInput)).resolves.toEqual(account);
    expect(post).toHaveBeenCalledWith("/api/v1/auth/register", {
      username: account.username,
      email: account.email,
      name: account.name,
      password: "Password123",
    });
  });
});
