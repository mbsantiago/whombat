import { SortIcon } from "@/lib/components/icons";
import MenuButton from "@/lib/components/ui/MenuButton";
import type { TaskSort } from "@/lib/utils/taskSort";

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
    <MenuButton
      label={
        <span className="inline-flex gap-2 items-center">
          <SortIcon className="w-4 h-4 stroke-2" />
          Sort
        </span>
      }
      title="Sort Tasks"
      tooltip="Choose the order of the tasks. It is also the order of the next and previous buttons."
      width="w-[28rem]"
    >
      {({ close }) => (
        <TaskSortMenu
          sort={sort}
          onChange={(next) => {
            onChange(next);
            close();
          }}
        />
      )}
    </MenuButton>
  );
}
