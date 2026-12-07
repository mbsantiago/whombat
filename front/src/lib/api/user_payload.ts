import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

export function getUserCreatePayload(data: types.UserCreate) {
  const { username, email, name, password } =
    schemas.UserCreateSchema.parse(data);

  return { username, email, name, password };
}
