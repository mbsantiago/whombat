import { z } from "zod";

import * as schemas from "@/lib/schemas";

export type User = z.infer<typeof schemas.UserSchema>;

export type AdminUser = z.infer<typeof schemas.AdminUserSchema>;

export type AdminUserCreate = z.input<typeof schemas.AdminUserCreateSchema>;

export type AdminUserPasswordForm = z.input<
  typeof schemas.AdminUserPasswordFormSchema
>;

export type AdminUserPasswordUpdate = z.input<
  typeof schemas.AdminUserPasswordUpdateSchema
>;

export type AdminUserStatusUpdate = z.input<
  typeof schemas.AdminUserStatusUpdateSchema
>;

export type AdminUserAdminUpdate = z.input<
  typeof schemas.AdminUserAdminUpdateSchema
>;

export type Login = z.input<typeof schemas.LoginSchema>;

export type UserCreate = z.input<typeof schemas.UserCreateSchema>;

export type UserUpdate = z.input<typeof schemas.UserUpdateSchema>;

export type PasswordUpdate = z.input<typeof schemas.PasswordUpdateSchema>;
