import { FilterIcon } from "@/lib/components/icons";
import { Dialog } from "@/lib/components/ui";

export default function FilterButton({
  children,
  title,
  count = 0,
}: {
  children: (props: { close: () => void }) => React.ReactNode;
  title: string;
  /** Number of applied filters, shown next to the label when above zero. */
  count?: number;
}) {
  return (
    <Dialog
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
      width="max-w-3xl"
      mode="text"
      variant="info"
      title={title}
    >
      {children}
    </Dialog>
  );
}
