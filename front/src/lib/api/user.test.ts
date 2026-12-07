import type { AxiosInstance } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import { registerUserAPI } from "./user";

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

describe("user API", () => {
  it("omits password confirmation when creating the first user", async () => {
    const post = vi.fn().mockResolvedValue({ data: account });
    const api = registerUserAPI({ post } as unknown as AxiosInstance);

    await expect(api.first(createInput)).resolves.toEqual(account);
    expect(post).toHaveBeenCalledWith("/api/v1/users/first/", {
      username: account.username,
      email: account.email,
      name: account.name,
      password: "Password123",
    });
  });
});
