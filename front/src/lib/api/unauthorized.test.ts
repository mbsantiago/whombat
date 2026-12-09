import axios, { type AxiosAdapter } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import { redirectToLoginOnUnauthorized } from "./unauthorized";

function createInstance(status: number) {
  const adapter: AxiosAdapter = async (config) => {
    const response = { data: {}, status, statusText: "", headers: {}, config };
    if (status >= 400) {
      throw new axios.AxiosError("failed", undefined, config, null, response);
    }
    return response;
  };
  return axios.create({ adapter });
}

describe("redirectToLoginOnUnauthorized", () => {
  it("redirects to login when a protected route answers 401", async () => {
    const navigate = vi.fn();
    const instance = createInstance(401);
    redirectToLoginOnUnauthorized(instance, navigate);

    await expect(instance.get("/api/v1/tags/")).rejects.toBeDefined();

    expect(navigate).toHaveBeenCalledWith(
      expect.stringMatching(/^\/login\?back=/),
    );
  });

  it("does not redirect when the login request itself is rejected", async () => {
    const navigate = vi.fn();
    const instance = createInstance(401);
    redirectToLoginOnUnauthorized(instance, navigate);

    await expect(instance.post("/api/v1/auth/login")).rejects.toBeDefined();

    expect(navigate).not.toHaveBeenCalled();
  });

  it("does not redirect for other errors", async () => {
    const navigate = vi.fn();
    const instance = createInstance(404);
    redirectToLoginOnUnauthorized(instance, navigate);

    await expect(instance.get("/api/v1/tags/")).rejects.toBeDefined();

    expect(navigate).not.toHaveBeenCalled();
  });
});
