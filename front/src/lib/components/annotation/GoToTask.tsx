import { type FormEvent, useState } from "react";

import Input from "@/lib/components/inputs/Input";
import Select, { type Option } from "@/lib/components/inputs/Select";
import Button from "@/lib/components/ui/Button";
import type { AnnotationTask } from "@/lib/types";
import { GO_TO_LABELS, type GoToKind, goToTask } from "@/lib/utils/goToTask";

const OPTIONS: Option<GoToKind>[] = (
  Object.keys(GO_TO_LABELS) as GoToKind[]
).map((kind) => ({ id: kind, label: GO_TO_LABELS[kind], value: kind }));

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

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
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
      <div className="flex flex-row gap-2 items-center">
        <div className="flex flex-row flex-1 items-center min-w-0">
          <div className="w-72 shrink-0 [&_button]:rounded-r-none [&_button]:ring-0">
            <Select
              label="Go to"
              selected={OPTIONS.find((option) => option.value === kind)!}
              onChange={setKind}
              options={OPTIONS}
              placement="bottom-start"
            />
          </div>
          <Input
            aria-label={`${GO_TO_LABELS[kind]} UUID`}
            className="-ml-px font-mono rounded-l-none focus:z-10"
            placeholder="00000000-0000-0000-0000-000000000000"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            aria-invalid={error != null}
            aria-describedby={error != null ? "go-to-error" : undefined}
          />
        </div>
        <Button type="submit" variant="primary" disabled={isLoading}>
          {isLoading ? "Searching..." : "Go"}
        </Button>
      </div>
      {error != null && (
        <p id="go-to-error" role="alert" className="text-sm text-red-500">
          {error}
        </p>
      )}
    </form>
  );
}
