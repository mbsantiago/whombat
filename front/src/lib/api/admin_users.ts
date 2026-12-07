import type { AxiosInstance } from "axios";
import { z } from "zod";

import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

const DEFAULT_ENDPOINTS = {
  list: "/api/v1/admin/users/",
  password: (userId: string) => `/api/v1/admin/users/${userId}/password`,
  status: (userId: string) => `/api/v1/admin/users/${userId}/status`,
  administrator: (userId: string) =>
    `/api/v1/admin/users/${userId}/administrator`,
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

  async function setStatus(
    userId: string,
    status: types.AdminUserStatusUpdate,
  ): Promise<types.AdminUser> {
    const body = schemas.AdminUserStatusUpdateSchema.parse(status);
    const { data } = await instance.patch(endpoints.status(userId), body);
    return schemas.AdminUserSchema.parse(data);
  }

  async function setAdministrator(
    userId: string,
    administrator: types.AdminUserAdminUpdate,
  ): Promise<types.AdminUser> {
    const body = schemas.AdminUserAdminUpdateSchema.parse(administrator);
    const { data } = await instance.patch(
      endpoints.administrator(userId),
      body,
    );
    return schemas.AdminUserSchema.parse(data);
  }

  return {
    list,
    create,
    replacePassword,
    setStatus,
    setAdministrator,
  } as const;
}
