import { Menu, MenuButton, MenuItem, MenuItems } from "@headlessui/react";
import { type FormEvent, useState } from "react";

import Input from "@/lib/components/inputs/Input";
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
            <Input
              autoFocus
              className="font-mono"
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
          className="z-50 py-1 text-sm rounded-md ring-1 shadow-lg focus:outline-hidden text-stone-800 bg-stone-50 ring-stone-300 dark:text-stone-200 dark:bg-stone-700 dark:ring-stone-600"
        >
          {KINDS.map((k) => (
            <MenuItem key={k}>
              <button
                type="button"
                className="block py-2 pr-4 pl-4 w-full text-left outline-hidden cursor-pointer data-focus:bg-stone-200 data-focus:text-stone-900 dark:data-focus:bg-stone-600 dark:data-focus:text-stone-100"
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
