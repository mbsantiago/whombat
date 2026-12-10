import { SortIcon } from "@/lib/components/icons";
import { Dialog } from "@/lib/components/ui";
import { TASK_SORT_LABELS, type TaskSort } from "@/lib/utils/taskSort";

import TaskSortMenu from "./TaskSortMenu";

/** A button that opens the menu to choose how the tasks are ordered. */
export default function SortButton({
  sort,
  onChange,
}: {
  sort: TaskSort;
  onChange: (sort: TaskSort) => void;
}) {
  return (
    <Dialog
      label={
        <span className="inline-flex gap-2 items-center">
          <SortIcon className="w-4 h-4 stroke-2" />
          Sort
          <span className="text-xs font-normal text-stone-500">
            {TASK_SORT_LABELS[sort.key]}
          </span>
        </span>
      }
      mode="text"
      variant="info"
      title="Sort Tasks"
    >
      {() => <TaskSortMenu sort={sort} onChange={onChange} />}
    </Dialog>
  );
}
