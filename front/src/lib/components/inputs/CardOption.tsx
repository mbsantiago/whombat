import classNames from "classnames";
import type { ComponentType, ReactNode, SVGProps } from "react";

import { TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/components/ui/surfaces";

export type CardOptionData<Value extends string> = {
  value: Value;
  label: ReactNode;
  description: ReactNode;
  icon?: ComponentType<SVGProps<SVGSVGElement>>;
};

/** One selectable radio option styled as a card. */
export default function CardOption<Value extends string>({
  name,
  option,
  selected,
  onChange,
}: {
  name: string;
  option: CardOptionData<Value>;
  selected: boolean;
  onChange: (value: Value) => void;
}) {
  const id = `${name}-${option.value}`;
  const Icon = option.icon;

  return (
    <label
      htmlFor={id}
      className={classNames(
        "flex min-h-24 cursor-pointer flex-col gap-2 rounded-md border-2 p-4 transition-colors",
        "focus-within:outline-none focus-within:ring-2 focus-within:ring-emerald-600 focus-within:ring-offset-2",
        selected
          ? "border-emerald-700 bg-emerald-50 dark:border-emerald-400 dark:bg-emerald-950/40"
          : "border-stone-300 bg-white hover:border-stone-500 dark:border-stone-600 dark:bg-stone-800 dark:hover:border-stone-400",
      )}
    >
      <input
        id={id}
        type="radio"
        name={name}
        value={option.value}
        checked={selected}
        onChange={() => onChange(option.value)}
        className="sr-only"
      />
      <span className="flex items-center gap-3">
        {Icon && (
          <Icon
            aria-hidden="true"
            className={classNames(
              "h-6 w-6 shrink-0",
              selected
                ? "text-emerald-800 dark:text-emerald-300"
                : "text-stone-500 dark:text-stone-400",
            )}
          />
        )}
        <span className={`font-semibold ${TEXT_PRIMARY}`}>{option.label}</span>
      </span>
      <span className={`text-sm leading-5 ${TEXT_SECONDARY}`}>
        {option.description}
      </span>
    </label>
  );
}
