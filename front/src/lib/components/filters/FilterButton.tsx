import { FilterIcon } from "@/lib/components/icons";
import MenuButton from "@/lib/components/ui/MenuButton";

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
    <MenuButton
      title={title}
      tooltip="Show only the tasks that match filters, such as their status, tags or recording date."
      label={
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
      }
    >
      {children}
    </MenuButton>
  );
}
