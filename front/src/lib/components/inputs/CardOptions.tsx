import type { ReactNode } from "react";

import CardOption from "./CardOption";
import type { CardOptionData } from "./CardOption";

/** A labelled group of selectable radio cards. */
export default function CardOptions<Value extends string>({
  legend,
  name,
  options,
  value,
  onChange,
  columns = 3,
}: {
  legend: ReactNode;
  name: string;
  options: readonly CardOptionData<Value>[];
  value: Value;
  onChange: (value: Value) => void;
  columns?: 2 | 3;
}) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-stone-700 dark:text-stone-200">
        {legend}
      </legend>
      <div
        className={`grid grid-cols-1 gap-3 ${
          columns === 2 ? "sm:grid-cols-2" : "sm:grid-cols-3"
        }`}
      >
        {options.map((option) => (
          <CardOption
            key={option.value}
            name={name}
            option={option}
            selected={value === option.value}
            onChange={onChange}
          />
        ))}
      </div>
    </fieldset>
  );
}
