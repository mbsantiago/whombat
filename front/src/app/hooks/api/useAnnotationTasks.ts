import { useMemo } from "react";

import api from "@/app/api";
import useFilter from "@/lib/hooks/utils/useFilter";
import usePagedQuery from "@/lib/hooks/utils/usePagedQuery";
import type { AnnotationTaskFilter } from "@/lib/types";
import {
  DEFAULT_TASK_SORT,
  type TaskSort,
  toSortBy,
} from "@/lib/utils/taskSort";

const emptyFilter: AnnotationTaskFilter = {};
const _fixed: (keyof AnnotationTaskFilter)[] = [];

export default function useAnnotationTasks({
  filter: initialFilter = emptyFilter,
  fixed = _fixed,
  pageSize = 10,
  sort = DEFAULT_TASK_SORT,
  enabled = true,
}: {
  filter?: AnnotationTaskFilter;
  fixed?: (keyof AnnotationTaskFilter)[];
  pageSize?: number;
  /** The order of the tasks. */
  sort?: TaskSort;
  enabled?: boolean;
} = {}) {
  const filter = useFilter<AnnotationTaskFilter>({
    defaults: initialFilter,
    fixed,
  });

  const params = useMemo(
    () => ({
      sort_by: toSortBy(sort),
      seed: sort.key === "random" ? sort.seed : undefined,
    }),
    [sort],
  );

  const { query, pagination, items, total, queryKey } = usePagedQuery({
    name: "annotation_tasks",
    queryFn: api.annotationTasks.getMany,
    pageSize,
    filter: filter.filter,
    params,
    enabled,
  });

  return {
    ...query,
    items,
    filter,
    pagination,
    total,
    queryKey,
  };
}
