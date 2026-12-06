import type { AxiosInstance } from "axios";
import { z } from "zod";

import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

const DEFAULT_ENDPOINTS = {
  list: "/api/v1/admin/users/",
  password: (userId: string) => `/api/v1/admin/users/${userId}/password`,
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

  async function create(user: types.AdminUserCreate): Promise<types.AdminUser> {
    const body = schemas.AdminUserCreateSchema.parse(user);
    const { data } = await instance.post(endpoints.list, body);
    return schemas.AdminUserSchema.parse(data);
  }

  async function replacePassword(
    userId: string,
    password: types.AdminUserPasswordUpdate,
  ): Promise<types.AdminUser> {
    const body = schemas.AdminUserPasswordUpdateSchema.parse(password);
    const { data } = await instance.put(endpoints.password(userId), body);
    return schemas.AdminUserSchema.parse(data);
  }

  return { list, create, replacePassword } as const;
}
