import { Listbox } from "@headlessui/react";
import type { ReactNode } from "react";

import { CheckIcon, ExpandIcon } from "@/lib/components/icons";
import { Submit } from "@/lib/components/inputs/index";
import { FLOATING_SURFACE } from "@/lib/components/ui/surfaces";

export type Option<T> = {
  id: string | number;
  label: ReactNode;
  /** A shorter label for the closed select. The list shows the full `label`. */
  short?: ReactNode;
  value: T;
  disabled?: boolean;
};

export default function Select<T>({
  label,
  selected,
  onChange,
  options,
  placement = "top-end",
  compact = false,
  menuWidth = "w-(--button-width)",
}: {
  label?: string;
  selected: Option<T>;
  onChange: (value: T) => void;
  options: Option<T>[];
  placement?:
    | "top-end"
    | "top-start"
    | "bottom-end"
    | "bottom-start"
    | "bottom";
  /** A narrower button, for a select that is part of an input group. */
  compact?: boolean;
  /** Width classes of the list, for when the button is narrower than its options. */
  menuWidth?: string;
}) {
  return (
    <Listbox value={selected.value} onChange={onChange}>
      <div className="relative">
        <Listbox.Button as="div" className="inline-flex gap-2 w-full">
          {label ? (
            <div className="my-auto inline-block">
              <Listbox.Label className="text-sm text-stone-500 dark:text-stone-400 whitespace-nowrap">
                {label}
              </Listbox.Label>
            </div>
          ) : null}
          <Submit
            type="button"
            className={`w-full min-w-0 cursor-default border pl-3 text-left ${
              compact ? "pr-8" : "pr-10"
            }`}
          >
            <span className="block truncate">
              {selected.short ?? selected.label}
            </span>
            <span className="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2">
              <ExpandIcon
                className="h-5 w-5 text-stone-400"
                aria-hidden="true"
              />
            </span>
          </Submit>
        </Listbox.Button>
        <Listbox.Options
          anchor={{
            to: placement.replace("-", " ") as
              | "top end"
              | "top start"
              | "bottom end"
              | "bottom start"
              | "bottom",
            gap: 4,
          }}
          transition
          className={`max-h-60 ${menuWidth} overflow-auto py-1 text-base focus:outline-hidden sm:text-sm transition duration-100 ease-in data-closed:opacity-0 ${FLOATING_SURFACE}`}
        >
          {options.map((option) => (
            <Listbox.Option
              key={option.id}
              value={option.value}
              className={({ active }) =>
                `relative cursor-default select-none py-2 pl-10 pr-4 ${
                  active
                    ? "bg-amber-100 text-amber-900"
                    : "text-stone-900 dark:text-stone-300"
                }`
              }
            >
              {({ selected }) => (
                <>
                  <span
                    className={`block truncate ${
                      selected ? "font-medium" : "font-normal"
                    }`}
                  >
                    {option.label}
                  </span>
                  {selected ? (
                    <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-amber-600">
                      <CheckIcon className="h-5 w-5" aria-hidden="true" />
                    </span>
                  ) : null}
                </>
              )}
            </Listbox.Option>
          ))}
        </Listbox.Options>
      </div>
    </Listbox>
  );
}
