import type { AxiosInstance } from "axios";
import { z } from "zod";

import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

const DEFAULT_ENDPOINTS = {
  list: "/api/v1/admin/users/",
};

export function registerAdminUsersAPI(
  instance: AxiosInstance,
  endpoints: typeof DEFAULT_ENDPOINTS = DEFAULT_ENDPOINTS,
) {
  async function list({ search }: { search?: string } = {}): Promise<
    types.AdminUser[]
  > {
    const { data } = await instance.get(endpoints.list, {
      params: search ? { search } : undefined,
    });
    return z.array(schemas.AdminUserSchema).parse(data);
  }

  return { list } as const;
}
