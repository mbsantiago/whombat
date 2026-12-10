import type { ReactNode } from "react";

import Button from "@/lib/components/ui/Button";
import Popover from "@/lib/components/ui/Popover";
import Tooltip from "@/lib/components/ui/Tooltip";

/** A button that opens a card with a menu just below it. */
export default function MenuButton({
  label,
  title,
  tooltip,
  children,
  width = "w-[32rem]",
}: {
  /** The content of the button. */
  label: ReactNode;
  /** Names the menu for screen readers. */
  title: string;
  /** Explains what the button does, shown on hover while the menu is closed. */
  tooltip?: ReactNode;
  children: (props: { close: () => void }) => ReactNode;
  /** Width classes of the card. */
  width?: string;
}) {
  return (
    <Popover
      placement="bottom-start"
      // The cards stacked on the menu may overflow it, so the panel must not clip or scroll.
      panelClassName={`${width} max-w-[95vw] overflow-visible!`}
      button={({ open }) => (
        <Tooltip
          tooltip={tooltip}
          placement="bottom"
          disabled={open || tooltip == null}
        >
          <Button mode="text" variant="info">
            {label}
          </Button>
        </Tooltip>
      )}
    >
      {({ close }) => (
        <div
          role="region"
          aria-label={title}
          className="p-4 rounded-lg shadow-lg bg-stone-50 text-stone-700 ring-1 ring-stone-900/10 dark:bg-stone-700 dark:text-stone-300 dark:ring-stone-600"
        >
          {children({ close })}
        </div>
      )}
    </Popover>
  );
}
