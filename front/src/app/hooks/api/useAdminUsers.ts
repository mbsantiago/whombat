import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useState } from "react";
import { useDebounce } from "react-use";

import api from "@/app/api";
import type { AdminUserCreate } from "@/lib/types";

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
  const queryClient = useQueryClient();
  const [errorMessage, setErrorMessage] = useState<string>();
  const mutation = useMutation({
    mutationFn: (user: AdminUserCreate) => api.adminUsers.create(user),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  async function submit(user: AdminUserCreate) {
    setErrorMessage(undefined);
    try {
      await mutation.mutateAsync(user);
    } catch (error) {
      setErrorMessage(getCreateErrorMessage(error));
      throw error;
    } finally {
      mutation.reset();
    }
  }

  function reset() {
    mutation.reset();
    setErrorMessage(undefined);
  }

  return { submit, isPending: mutation.isPending, errorMessage, reset };
}

export function useReplaceAdminUserPassword() {
  const queryClient = useQueryClient();
  const [errorMessage, setErrorMessage] = useState<string>();
  const mutation = useMutation({
    mutationFn: ({ userId, password }: { userId: string; password: string }) =>
      api.adminUsers.replacePassword(userId, { password }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  async function submit(userId: string, password: string) {
    setErrorMessage(undefined);
    try {
      await mutation.mutateAsync({ userId, password });
    } catch (error) {
      setErrorMessage(getPasswordErrorMessage(error));
      throw error;
    } finally {
      mutation.reset();
    }
  }

  function reset() {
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
