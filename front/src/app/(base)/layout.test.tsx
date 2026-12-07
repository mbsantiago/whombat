import { render, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

const { replace, push } = vi.hoisted(() => ({
  replace: vi.fn(),
  push: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/admin",
  useSearchParams: () => new URLSearchParams(),
  useRouter: () => ({ replace, push }),
}));

vi.mock("@/app/hooks/api/useActiveUser", () => ({
  default: () => ({ data: undefined, isLoading: false, isError: true }),
}));

import Layout from "./layout";

describe("authenticated app layout", () => {
  it("returns unauthenticated /admin visitors to login with the route preserved", async () => {
    render(
      <Layout>
        <p>Admin content</p>
      </Layout>,
    );

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/login?back=%2Fadmin");
    });
  });
});
