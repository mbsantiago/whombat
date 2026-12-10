import { Menu, MenuButton, MenuItem, MenuItems } from "@headlessui/react";
import { type FormEvent, useState } from "react";

import Button from "@/lib/components/ui/Button";
import { DialogOverlay } from "@/lib/components/ui/Dialog";
import type { AnnotationTask } from "@/lib/types";
import { GO_TO_LABELS, type GoToKind, goToTask } from "@/lib/utils/goToTask";

const KINDS: GoToKind[] = ["task", "clip_annotation", "sound_event_annotation"];

function GoToDialog({
  kind,
  lookup,
  onFound,
  onClose,
}: {
  kind: GoToKind;
  lookup: (kind: GoToKind, uuid: string) => Promise<AnnotationTask>;
  onFound: (task: AnnotationTask) => void;
  onClose: () => void;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const label = GO_TO_LABELS[kind];

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setIsLoading(true);
    setError(null);
    const result = await goToTask(value, (uuid) => lookup(kind, uuid));
    setIsLoading(false);
    if (result.status === "found") {
      onFound(result.task);
      onClose();
    } else {
      setError(result.message);
    }
  };

  return (
    <DialogOverlay title={`Go to ${label.toLowerCase()}`} onClose={onClose}>
      {() => (
        <form
          className="flex flex-col gap-2 w-full min-w-[24rem]"
          onSubmit={handleSubmit}
        >
          <label className="flex flex-col gap-1 text-sm text-stone-500 dark:text-stone-400">
            {label} UUID
            <input
              autoFocus
              className="p-2 font-mono rounded-md border border-stone-300 bg-stone-50 dark:border-stone-600 dark:bg-stone-800"
              placeholder="00000000-0000-0000-0000-000000000000"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              aria-invalid={error != null}
              aria-describedby={error != null ? "go-to-error" : undefined}
            />
          </label>
          {error != null && (
            <p id="go-to-error" role="alert" className="text-sm text-red-500">
              {error}
            </p>
          )}
          <div className="flex justify-end">
            <Button type="submit" variant="primary" disabled={isLoading}>
              {isLoading ? "Searching..." : "Go"}
            </Button>
          </div>
        </form>
      )}
    </DialogOverlay>
  );
}

/**
 * A menu to jump to an annotation task from the UUID of the task, its clip
 * annotation or one of its sound event annotations.
 */
export default function GoToMenu({
  lookup,
  onFound,
}: {
  /** Fetch the task for a UUID. Reject with a 404 when it is not in the project. */
  lookup: (kind: GoToKind, uuid: string) => Promise<AnnotationTask>;
  /** Called with the task to open. */
  onFound: (task: AnnotationTask) => void;
}) {
  const [kind, setKind] = useState<GoToKind | null>(null);
  return (
    <>
      <Menu as="div" className="relative inline-block text-left">
        <MenuButton
          as={Button}
          mode="text"
          variant="info"
          className="whitespace-nowrap"
        >
          Go to
        </MenuButton>
        <MenuItems
          anchor="bottom start"
          className="z-50 p-1 rounded-md border shadow-lg bg-stone-50 border-stone-200 dark:bg-stone-800 dark:border-stone-700"
        >
          {KINDS.map((k) => (
            <MenuItem key={k}>
              <button
                type="button"
                className="block px-3 py-1 w-full text-sm text-left rounded data-[focus]:bg-stone-200 dark:data-[focus]:bg-stone-700"
                onClick={() => setKind(k)}
              >
                {GO_TO_LABELS[k]}
              </button>
            </MenuItem>
          ))}
        </MenuItems>
      </Menu>
      {kind != null && (
        <GoToDialog
          kind={kind}
          lookup={lookup}
          onFound={onFound}
          onClose={() => setKind(null)}
        />
      )}
    </>
  );
}
