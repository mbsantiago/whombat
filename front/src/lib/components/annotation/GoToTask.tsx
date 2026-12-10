import classNames from "classnames";
import { type FormEvent, useState } from "react";

import { NextIcon } from "@/lib/components/icons";
import Input from "@/lib/components/inputs/Input";
import Select, { type Option } from "@/lib/components/inputs/Select";
import {
  BACKGROUND_STYLE,
  BORDER_STYLE,
  FOCUS_STYLE,
} from "@/lib/components/inputs/styles";
import type { AnnotationTask } from "@/lib/types";
import {
  GO_TO_LABELS,
  GO_TO_SHORT_LABELS,
  type GoToKind,
  goToTask,
} from "@/lib/utils/goToTask";

const OPTIONS: Option<GoToKind>[] = (
  Object.keys(GO_TO_LABELS) as GoToKind[]
).map((kind) => ({
  id: kind,
  label: GO_TO_LABELS[kind],
  short: GO_TO_SHORT_LABELS[kind],
  value: kind,
}));

/**
 * A form to jump to an annotation task from the UUID of the task, its clip
 * annotation or one of its sound event annotations.
 */
export default function GoToTask({
  lookup,
  onFound,
}: {
  /** Fetch the task for a UUID. Reject with a 404 when it is not in the project. */
  lookup: (kind: GoToKind, uuid: string) => Promise<AnnotationTask>;
  /** Called with the task to open. */
  onFound: (task: AnnotationTask) => void;
}) {
  const [kind, setKind] = useState<GoToKind>("task");
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const isEmpty = value.trim() === "";

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    // Nothing to look up, and nothing to report as invalid.
    if (isEmpty) return;
    setIsLoading(true);
    setError(null);
    const result = await goToTask(value, (uuid) => lookup(kind, uuid));
    setIsLoading(false);
    if (result.status === "found") {
      onFound(result.task);
    } else {
      setError(result.message);
    }
  };

  return (
    <form className="flex flex-col gap-2" onSubmit={handleSubmit}>
      <div className="flex flex-row items-stretch">
        <div className="w-28 shrink-0 [&_button]:rounded-r-none [&_button]:h-full">
          <Select
            selected={OPTIONS.find((option) => option.value === kind)!}
            onChange={setKind}
            options={OPTIONS}
            placement="bottom-start"
            compact
            menuWidth="w-64"
          />
        </div>
        <Input
          aria-label={`${GO_TO_LABELS[kind]} UUID`}
          className="-ml-px font-mono rounded-none focus:z-10"
          placeholder="00000000-0000-0000-0000-000000000000"
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            setError(null);
          }}
          aria-invalid={error != null}
          aria-describedby={error != null ? "go-to-error" : undefined}
        />
        <button
          type="submit"
          className={classNames(
            BORDER_STYLE,
            BACKGROUND_STYLE,
            FOCUS_STYLE,
            "-ml-px px-3 rounded-l-none focus:z-10",
            "text-stone-700 dark:text-stone-300",
            "enabled:hover:bg-stone-300 dark:enabled:hover:bg-stone-600",
            "disabled:opacity-50",
          )}
          aria-label="Go"
          title={isLoading ? "Searching..." : "Go to the task"}
          disabled={isLoading || isEmpty}
        >
          <NextIcon className="w-5 h-5" />
        </button>
      </div>
      {error != null && (
        <p id="go-to-error" role="alert" className="text-sm text-red-500">
          {error}
        </p>
      )}
    </form>
  );
}
