import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useRef, useState } from "react";
import { useDebounce } from "react-use";

import api from "@/app/api";
import type { AdminUser, AdminUserCreate } from "@/lib/types";

const SEARCH_DEBOUNCE_MS = 200;

export default function useAdminUsers(search: string, enabled = true) {
  const [debouncedSearch, setDebouncedSearch] = useState(search);

  useDebounce(() => setDebouncedSearch(search), SEARCH_DEBOUNCE_MS, [search]);

  return useQuery({
    queryKey: ["admin-users", debouncedSearch],
    queryFn: () => api.adminUsers.list({ search: debouncedSearch }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useCreateAdminUser() {
  return useAdminUserMutation(
    (user: AdminUserCreate) => api.adminUsers.create(user),
    getCreateErrorMessage,
  );
}

export function useReplaceAdminUserPassword() {
  const mutation = useAdminUserMutation(
    ({ userId, password }: { userId: string; password: string }) =>
      api.adminUsers.replacePassword(userId, { password }),
    getPasswordErrorMessage,
  );

  function submit(userId: string, password: string) {
    return mutation.submit({ userId, password });
  }

  return { ...mutation, submit };
}

export function useSetAdminUserStatus() {
  const mutation = useAdminUserMutation(
    ({ userId, isActive }: { userId: string; isActive: boolean }) =>
      api.adminUsers.setStatus(userId, { is_active: isActive }),
    getStatusErrorMessage,
  );

  function submit(userId: string, isActive: boolean) {
    return mutation.submit({ userId, isActive });
  }

  return { ...mutation, submit };
}

export function useSetAdminUserAdministrator() {
  const mutation = useAdminUserMutation(
    ({ userId, isSuperuser }: { userId: string; isSuperuser: boolean }) =>
      api.adminUsers.setAdministrator(userId, { is_superuser: isSuperuser }),
    getAdministratorErrorMessage,
    (queryClient) => queryClient.invalidateQueries({ queryKey: ["me"] }),
  );

  function submit(userId: string, isAdministrator: boolean) {
    return mutation.submit({ userId, isSuperuser: isAdministrator });
  }

  return { ...mutation, submit };
}

function useAdminUserMutation<TVariables>(
  mutationFn: (variables: TVariables) => Promise<AdminUser>,
  getErrorMessage: (error: unknown, variables: TVariables) => string,
  onSuccess?: (queryClient: QueryClient) => Promise<unknown>,
) {
  const queryClient = useQueryClient();
  const [errorMessage, setErrorMessage] = useState<string>();
  const operationId = useRef(0);
  const mutation = useMutation({
    mutationFn,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      await onSuccess?.(queryClient);
    },
  });

  async function submit(variables: TVariables) {
    const currentOperation = ++operationId.current;
    setErrorMessage(undefined);

    try {
      await mutation.mutateAsync(variables);
    } catch (error) {
      if (operationId.current === currentOperation) {
        setErrorMessage(getErrorMessage(error, variables));
      }
      throw error;
    } finally {
      if (operationId.current === currentOperation) mutation.reset();
    }
  }

  function reset() {
    operationId.current += 1;
    mutation.reset();
    setErrorMessage(undefined);
  }

  return { submit, isPending: mutation.isPending, errorMessage, reset };
}

function getCreateErrorMessage(error: unknown) {
  if (isAxiosError(error) && error.response?.status === 409) {
    return "An account with that username or email already exists. Choose different values.";
  }
  if (isAxiosError(error) && error.response?.status === 422) {
    return "Check the account details and password requirements.";
  }
  return "Could not create the account. Try again.";
}

function getPasswordErrorMessage(error: unknown) {
  if (isAxiosError(error) && error.response?.status === 404) {
    return "This account could not be found. Refresh the list and try again.";
  }
  if (isAxiosError(error) && error.response?.status === 422) {
    return "Use at least 8 characters, including a number and a letter.";
  }
  return "Could not replace the password. Try again.";
}

function getStatusErrorMessage(error: unknown) {
  const detail = getErrorDetail(error);
  if (detail === "Administrator accounts cannot be deactivated.") {
    return "Administrator accounts cannot be deactivated.";
  }
  if (isAxiosError(error) && error.response?.status === 404) {
    return "This account could not be found. Refresh the list and try again.";
  }
  return "Could not change account access. Refresh the list and try again.";
}

function getAdministratorErrorMessage(error: unknown) {
  const detail = getErrorDetail(error);
  if (detail === "Reactivate the user before promoting them.") {
    return "Reactivate this account before making them an administrator.";
  }
  if (detail === "Administrators can only demote themselves.") {
    return "You can only change your own administrator access.";
  }
  if (
    detail === "The installation must have at least one active administrator."
  ) {
    return "The installation must have at least one active administrator.";
  }
  if (isAxiosError(error) && error.response?.status === 404) {
    return "This account could not be found. Refresh the list and try again.";
  }
  return "Could not change administrator access. Refresh the list and try again.";
}

function getErrorDetail(error: unknown) {
  if (!isAxiosError(error)) return undefined;
  const data = error.response?.data;
  if (
    typeof data !== "object" ||
    data === null ||
    !("detail" in data) ||
    typeof data.detail !== "string"
  ) {
    return undefined;
  }
  return data.detail;
}
