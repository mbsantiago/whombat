import { FilterIcon } from "@/lib/components/icons";
import Button from "@/lib/components/ui/Button";
import Popover from "@/lib/components/ui/Popover";

/** A button that opens a menu with the filters just below it. */
export default function FilterButton({
  children,
  title,
  count = 0,
}: {
  children: (props: { close: () => void }) => React.ReactNode;
  /** Names the menu for screen readers. */
  title: string;
  /** Number of applied filters, shown next to the label when above zero. */
  count?: number;
}) {
  return (
    <Popover
      placement="bottom-start"
      panelClassName="w-[32rem] max-w-[95vw]"
      button={
        <Button mode="text" variant="info">
          <span className="inline-flex gap-2 items-center">
            <FilterIcon className="w-4 h-4 stroke-2" />
            Filter
            {count > 0 && (
              <span
                className="px-1.5 text-xs font-medium text-blue-600 bg-blue-50 rounded-md ring-1 ring-inset ring-blue-500/10"
                aria-label={`${count} applied`}
              >
                {count}
              </span>
            )}
          </span>
        </Button>
      }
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
