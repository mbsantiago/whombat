import classNames from "classnames";

import { DatasetIcon, LinkIcon } from "@/lib/components/icons";

const STORAGE_OPTIONS = [
  {
    value: "local",
    name: "Local",
    description: "Use recordings from a folder on this computer.",
    Icon: DatasetIcon,
  },
  {
    value: "s3",
    name: "S3",
    description: "Read recordings from an S3-compatible bucket.",
    Icon: LinkIcon,
  },
] as const;

export type DatasetStorageType = (typeof STORAGE_OPTIONS)[number]["value"];

/** A card-based choice between local and S3 dataset storage. */
export default function DatasetStorageSelector({
  value,
  onChange,
}: {
  value: DatasetStorageType;
  onChange: (value: DatasetStorageType) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-stone-700 dark:text-stone-200">
        Storage backend
      </legend>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {STORAGE_OPTIONS.map(({ value: option, name, description, Icon }) => {
          const selected = value === option;
          const id = `dataset-storage-${option}`;

          return (
            <label
              key={option}
              htmlFor={id}
              className={classNames(
                "relative flex min-h-28 cursor-pointer flex-col gap-3 rounded-md border-2 p-4 transition-colors",
                "focus-within:outline-none focus-within:ring-2 focus-within:ring-emerald-600 focus-within:ring-offset-2",
                selected
                  ? "border-emerald-700 bg-emerald-50 dark:border-emerald-400 dark:bg-emerald-950/40"
                  : "border-stone-300 bg-white hover:border-stone-500 dark:border-stone-600 dark:bg-stone-800 dark:hover:border-stone-400",
              )}
            >
              <input
                id={id}
                type="radio"
                name="dataset-storage-type"
                value={option}
                checked={selected}
                onChange={() => onChange(option)}
                className="sr-only"
              />
              <span className="flex items-center gap-3">
                <Icon
                  aria-hidden="true"
                  className={classNames(
                    "h-6 w-6 shrink-0",
                    selected
                      ? "text-emerald-800 dark:text-emerald-300"
                      : "text-stone-500 dark:text-stone-400",
                  )}
                />
                <span className="font-semibold text-stone-900 dark:text-stone-100">
                  {name}
                </span>
              </span>
              <span className="text-sm leading-5 text-stone-600 dark:text-stone-300">
                {description}
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
