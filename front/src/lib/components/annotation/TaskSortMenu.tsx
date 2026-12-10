import classNames from "classnames";

import {
  AscendingIcon,
  DescendingIcon,
  RefreshIcon,
} from "@/lib/components/icons";
import Button from "@/lib/components/ui/Button";
import {
  TEXT_PRIMARY,
  FLOATING_TEXT_SECONDARY,
} from "@/lib/components/ui/surfaces";
import {
  TASK_SORT_DESCRIPTIONS,
  TASK_SORT_KEYS,
  TASK_SORT_LABELS,
  type TaskSort,
  newSeed,
} from "@/lib/utils/taskSort";

/**
 * The options to choose how the annotation tasks are ordered. The same order
 * is used for the task bullets and for the next and previous task buttons.
 */
export default function TaskSortMenu({
  sort,
  onChange,
}: {
  sort: TaskSort;
  onChange: (sort: TaskSort) => void;
}) {
  return (
    <div className="flex flex-col gap-4 max-w-md">
      <div
        role="radiogroup"
        aria-label="Order tasks by"
        className="flex flex-col gap-2"
      >
        {TASK_SORT_KEYS.map((key) => {
          const isSelected = sort.key === key;
          return (
            <label
              key={key}
              className={classNames(
                "flex flex-row gap-3 items-start p-3 rounded-lg border cursor-pointer",
                "focus-within:ring-4 focus-within:ring-emerald-500/50",
                {
                  "border-emerald-500 bg-emerald-50 dark:bg-emerald-950":
                    isSelected,
                  "border-stone-300 hover:bg-stone-100 dark:border-stone-600 dark:hover:bg-stone-800":
                    !isSelected,
                },
              )}
            >
              <input
                type="radio"
                name="task-sort"
                className="mt-1 accent-emerald-500"
                checked={isSelected}
                onChange={() =>
                  // Picking random for the first time needs a fresh seed.
                  onChange({
                    ...sort,
                    key,
                    seed:
                      key === "random" && sort.seed === 0
                        ? newSeed()
                        : sort.seed,
                  })
                }
              />
              <span className="flex flex-col">
                <span className={`font-medium ${TEXT_PRIMARY}`}>
                  {TASK_SORT_LABELS[key]}
                </span>
                <span className={`text-sm ${FLOATING_TEXT_SECONDARY}`}>
                  {TASK_SORT_DESCRIPTIONS[key]}
                </span>
              </span>
            </label>
          );
        })}
      </div>
      {sort.key === "random" ? (
        <Button
          type="button"
          mode="text"
          variant="secondary"
          onClick={() => onChange({ ...sort, seed: newSeed() })}
        >
          <span className="inline-flex gap-2 items-center">
            <RefreshIcon className="w-4 h-4" />
            Reshuffle
          </span>
        </Button>
      ) : (
        <div
          role="group"
          aria-label="Direction"
          className="flex flex-row gap-2"
        >
          <Button
            type="button"
            mode="text"
            variant={sort.descending ? "secondary" : "primary"}
            aria-pressed={!sort.descending}
            onClick={() => onChange({ ...sort, descending: false })}
          >
            <span className="inline-flex gap-2 items-center">
              <AscendingIcon className="w-4 h-4" />
              Ascending
            </span>
          </Button>
          <Button
            type="button"
            mode="text"
            variant={sort.descending ? "primary" : "secondary"}
            aria-pressed={sort.descending}
            onClick={() => onChange({ ...sort, descending: true })}
          >
            <span className="inline-flex gap-2 items-center">
              <DescendingIcon className="w-4 h-4" />
              Descending
            </span>
          </Button>
        </div>
      )}
    </div>
  );
}
