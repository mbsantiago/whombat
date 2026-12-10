import { FC, useMemo } from "react";
import toast from "react-hot-toast";

import FilterBar from "@/lib/components/filters/FilterBar";
import FilterButton from "@/lib/components/filters/FilterButton";
import taskFilterDefs from "@/lib/components/filters/tasks";
import { NextIcon, PreviousIcon } from "@/lib/components/icons";
import ShortcutHelper from "@/lib/components/ShortcutHelper";
import Button from "@/lib/components/ui/Button";
import Dialog from "@/lib/components/ui/Dialog";
import KeyboardKey from "@/lib/components/ui/KeyboardKey";
import ProgressBar from "@/lib/components/ui/ProgressBar";
import Tooltip from "@/lib/components/ui/Tooltip";
import type {
  AnnotationTask,
  AnnotationTaskFilter,
  Shortcut,
} from "@/lib/types";
import { computeAnnotationTasksProgress } from "@/lib/utils/annotation_tasks";
import type { GoToKind } from "@/lib/utils/goToTask";
import type { TaskSort } from "@/lib/utils/taskSort";

import AnnotationTaskBulletList from "../annotation_tasks/AnnotationTaskBulletList";
import GoToTask from "./GoToTask";
import SortButton from "./SortButton";

const SHORTCUTS: Shortcut[] = [
  {
    label: "Previous Task",
    shortcut: "p",
    description:
      "Go to the previous task. The state of the current task will be preserved.",
  },
  {
    label: "Next Task",
    shortcut: "n",
    description:
      "Go to the next task. The state of the current task will be preserved.",
  },
  {
    label: "Select Annotation",
    shortcut: "s",
    description:
      "Toggle the selection tool for annotations. When toggled, clicking on an annotation will select it.",
  },
  {
    label: "Add Annotation",
    shortcut: "a",
    description:
      "Toggle the creation of new annotations. When toggled, clicking on the spectrogram will create a new annotation.",
  },
  {
    label: "Delete Annotation",
    shortcut: "d",
    description:
      "Toggle the deletion tool. When toggled, clicking on an annotation will delete it.",
  },
  {
    label: "Zoom",
    shortcut: "z",
    description:
      "Toggle the zoom tool. When toggled, draw a rectangle to zoom in on a region of the spectrogram.",
  },
  {
    label: "Toggle Play",
    shortcut: "space",
    description: "Toggle the play/pause of the audio",
  },
];

const FILTER_FIELDS = new Set<string>(
  taskFilterDefs.map((def) => def.field as string),
);

/** Count the filters the user applied, leaving out the fixed ones. */
function countActiveFilters(
  filter: AnnotationTaskFilter | undefined,
  fixedFilterFields: (keyof AnnotationTaskFilter)[] = [],
) {
  return Object.entries(filter ?? {}).filter(
    ([key, value]) =>
      value != null &&
      FILTER_FIELDS.has(key) &&
      !fixedFilterFields.includes(key as keyof AnnotationTaskFilter),
  ).length;
}

function AppliedFilters({
  filter,
  fixedFilterFields,
  count,
  onClearFilterField,
}: {
  filter?: AnnotationTaskFilter;
  fixedFilterFields?: (keyof AnnotationTaskFilter)[];
  count: number;
  onClearFilterField?: (field: keyof AnnotationTaskFilter) => void;
}) {
  return (
    <section aria-label="Applied filters" className="flex flex-col gap-2">
      <h4 className="text-sm font-medium text-stone-500 dark:text-stone-400">
        Applied filters
      </h4>
      {count === 0 ? (
        <p className="text-sm text-stone-500 dark:text-stone-400">
          No filters applied.
        </p>
      ) : (
        <FilterBar
          filter={filter}
          withLabel={false}
          filterDef={taskFilterDefs}
          fixedFilterFields={fixedFilterFields ?? []}
          onClearFilterField={onClearFilterField}
        />
      )}
    </section>
  );
}

function CurrentTask({ currentTask }: { currentTask?: AnnotationTask }) {
  return (
    <div className="inline-flex gap-1 items-center">
      <Tooltip
        tooltip={
          <div className="flex flex-col gap-2 p-1 min-w-[200px]">
            <div className="flex justify-between items-center">
              <span className="font-bold text-stone-400 dark:text-stone-500">
                Task ID
              </span>
            </div>
            <div className="relative group">
              <code className="block p-2 font-mono leading-relaxed text-blue-500 break-all rounded-sm border bg-stone-100 border-stone-200 dark:bg-stone-800 dark:border-stone-700">
                {currentTask?.uuid}
              </code>
            </div>
            <div className="flex gap-1.5 items-center italic text-stone-500">
              <KeyboardKey keys={["Click"]} />
              <span>to copy to clipboard</span>
            </div>
          </div>
        }
        placement="bottom-start"
        offset={0}
      >
        <Button
          variant="info"
          mode="text"
          onClick={() => {
            if (currentTask == null) return;
            navigator.clipboard.writeText(currentTask.uuid);
            toast.success("Task ID copied to clipboard");
          }}
          disabled={currentTask == null}
        >
          Current
        </Button>
      </Tooltip>
    </div>
  );
}

export default function AnnotationProgress({
  currentTask,
  instructions,
  tasks,
  filter,
  fixedFilterFields,
  onNext,
  onPrevious,
  onClearFilterField,
  onGoToTask,
  onLookupTask,
  sort,
  onChangeSort,
  isLoading = false,
  FilterMenu,
}: {
  currentTask?: AnnotationTask;
  instructions: string;
  tasks: AnnotationTask[];
  filter?: AnnotationTaskFilter;
  fixedFilterFields?: (keyof AnnotationTaskFilter)[];
  onClearFilterField?: (field: keyof AnnotationTaskFilter) => void;
  current?: number | null;
  onNext?: () => void;
  onPrevious?: () => void;
  onGoToTask?: (task: AnnotationTask) => void;
  /** Fetch the task for a UUID, scoped to the project. Enables the "Go to" menu. */
  onLookupTask?: (kind: GoToKind, uuid: string) => Promise<AnnotationTask>;
  /** The order of the tasks. Together with `onChangeSort` it enables the "Sort" menu. */
  sort?: TaskSort;
  onChangeSort?: (sort: TaskSort) => void;
  /** Whether the task list is still loading. */
  isLoading?: boolean;
  FilterMenu?: FC<{ close: () => void }>;
}) {
  const {
    missing: pending,
    completed: complete,
    verified,
    needReview,
    total,
  } = useMemo(() => computeAnnotationTasksProgress(tasks), [tasks]);

  const position = useMemo(
    () =>
      currentTask == null
        ? -1
        : tasks.findIndex((task) => task.uuid === currentTask.uuid),
    [currentTask, tasks],
  );
  const activeFilters = useMemo(
    () => countActiveFilters(filter, fixedFilterFields),
    [filter, fixedFilterFields],
  );

  // A task opened by UUID can be outside the filters, and so not in the list.
  const handleFound = (task: AnnotationTask) => {
    onGoToTask?.(task);
    if (!isLoading && !tasks.some((item) => item.uuid === task.uuid)) {
      toast("This task is outside the current filters.");
    }
  };

  return (
    <div className="inline-flex gap-1 items-center w-full h-full">
      <Tooltip
        tooltip={
          <div className="inline-flex gap-2 items-center">
            Previous Task
            <div className="text-xs">
              <KeyboardKey keys={["p"]} />
            </div>
          </div>
        }
        placement="bottom"
      >
        <Button mode="text" padding="p-1" onClick={onPrevious}>
          <PreviousIcon className="inline-block w-8 h-8" />
        </Button>
      </Tooltip>
      <div className="inline-flex gap-4 items-center px-2 h-full rounded-lg border grow dark:border-stone-800">
        <div className="inline-flex gap-3 items-center">
          <CurrentTask currentTask={currentTask} />
          <span className="inline-flex gap-1 items-center text-sm whitespace-nowrap">
            <span className="text-stone-500">#:</span>
            <span className="font-bold text-blue-500">
              {position !== -1 && position + 1}
            </span>
          </span>
          <ShortcutHelper shortcuts={SHORTCUTS} />
          <Dialog
            mode="text"
            variant="info"
            title="Annotation Instructions"
            label="Instructions"
            width="max-w-prose"
          >
            {() => (
              <p className="max-w-prose whitespace-pre-wrap">{instructions}</p>
            )}
          </Dialog>
          <span className="inline-flex gap-1 items-center text-sm whitespace-nowrap">
            <span className="text-stone-500">Progress:</span>
            <div className="w-36">
              <ProgressBar
                error={needReview}
                verified={verified}
                total={total}
                complete={complete}
                className="mb-0"
              />
            </div>
          </span>
        </div>
        <span className="inline-flex gap-1 items-center text-sm whitespace-nowrap text-stone-500">
          <span>Remaining:</span>
          <span className="font-medium text-blue-500">{pending}</span>/{total}
        </span>
        <Dialog
          mode="text"
          variant="info"
          title="Go to"
          label="Go to"
          width="max-w-prose"
        >
          {({ close }) => (
            <div className="flex flex-col gap-4">
              {onLookupTask != null && (
                <GoToTask
                  lookup={onLookupTask}
                  onFound={(task) => {
                    handleFound(task);
                    close();
                  }}
                />
              )}
              <AnnotationTaskBulletList
                tasks={tasks}
                onTaskClick={(task) => {
                  onGoToTask?.(task);
                  close();
                }}
                currentTask={currentTask ?? undefined}
              />
            </div>
          )}
        </Dialog>
        {sort != null && onChangeSort != null && (
          <SortButton sort={sort} onChange={onChangeSort} />
        )}
        <FilterButton title="Filter Tasks" count={activeFilters}>
          {({ close }) => (
            <div className="flex flex-col gap-4">
              <AppliedFilters
                filter={filter}
                fixedFilterFields={fixedFilterFields}
                count={activeFilters}
                onClearFilterField={onClearFilterField}
              />
              {FilterMenu != null && <FilterMenu close={close} />}
            </div>
          )}
        </FilterButton>
      </div>
      <Tooltip
        tooltip={
          <div className="inline-flex gap-2 items-center">
            Next Task
            <div className="text-xs">
              <KeyboardKey keys={["n"]} />
            </div>
          </div>
        }
        placement="bottom"
      >
        <Button mode="text" padding="p-1" onClick={onNext}>
          <NextIcon className="inline-block w-8 h-8" />
        </Button>
      </Tooltip>
    </div>
  );
}
