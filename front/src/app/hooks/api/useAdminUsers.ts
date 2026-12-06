import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useDebounce } from "react-use";

import api from "@/app/api";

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
