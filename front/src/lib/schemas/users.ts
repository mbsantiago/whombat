import { z } from "zod";

export const UserSchema = z.object({
  id: z.string().uuid(),
  username: z.string(),
  email: z.string().email().optional(),
  name: z.string().nullable().optional(),
  is_active: z.boolean().optional(),
  is_superuser: z.boolean().optional(),
});

export const AdminUserSchema = UserSchema.extend({
  email: z.string().email().nullable().optional(),
  is_active: z.boolean(),
  is_superuser: z.boolean(),
});

export const UserCreateSchema = z
  .object({
    email: z.string().email(),
    username: z.string(),
    password: z.string(),
    password_confirm: z.string(),
    name: z.string(),
    is_superuser: z.boolean().optional(),
  })
  .refine((data) => data.password === data.password_confirm, {
    message: "Passwords do not match",
    path: ["password_confirm"],
  });

const AdminPasswordSchema = z
  .string()
  .min(8, "Use at least 8 characters.")
  .refine((password) => /[A-Za-z]/.test(password), {
    message: "Include at least one letter.",
  })
  .refine((password) => /\d/.test(password), {
    message: "Include at least one number.",
  });

export const AdminUserCreateSchema = z
  .object({
    username: z.string().min(1, "Username is required."),
    name: z.string(),
    email: z.string().email("Enter a valid email address."),
    password: AdminPasswordSchema,
    password_confirm: z.string(),
  })
  .refine((data) => data.password === data.password_confirm, {
    message: "Passwords do not match.",
    path: ["password_confirm"],
  });

export const AdminUserPasswordFormSchema = z
  .object({
    password: AdminPasswordSchema,
    password_confirm: z.string(),
  })
  .refine((data) => data.password === data.password_confirm, {
    message: "Passwords do not match.",
    path: ["password_confirm"],
  });

export const AdminUserPasswordUpdateSchema = z.object({
  password: AdminPasswordSchema,
});

export const AdminUserStatusUpdateSchema = z.object({
  is_active: z.boolean(),
});

export const AdminUserAdminUpdateSchema = z.object({
  is_superuser: z.boolean(),
});

export const UserUpdateSchema = z.object({
  username: z.string().optional(),
  email: z.string().optional(),
  name: z.string().optional(),
  password: z.string().optional(),
});

export const LoginSchema = z.object({
  username: z.string(),
  password: z.string(),
});

export const PasswordUpdateSchema = z
  .object({
    old_password: z.string(),
    new_password: z.string(),
  })
  .refine((data) => data.old_password !== data.new_password, {
    message: "New password must be different from old password",
  });
