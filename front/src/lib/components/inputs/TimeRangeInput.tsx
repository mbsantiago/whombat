import { Time, parseTime } from "@internationalized/date";
import classNames from "classnames";

import { CloseIcon, TimeIcon } from "@/lib/components/icons";
import { FLOATING_TEXT_SECONDARY } from "@/lib/components/ui/surfaces";

import { SegmentedTimeField } from "./FieldSegments";
import { BACKGROUND_STYLE, BORDER_STYLE, TEXT_STYLE } from "./styles";

/** A time-of-day range. Each end is optional and inclusive. */
export type TimeRangeValue = {
  /** Start of the range as `HH:MM:SS`, or empty for no lower bound. */
  from?: string | null;
  /** End of the range as `HH:MM:SS`, or empty for no upper bound. */
  to?: string | null;
};

function toTime(value: string | null | undefined): Time | null {
  if (!value) return null;
  try {
    return parseTime(value);
  } catch {
    return null;
  }
}

function toString(value: Time | null): string | null {
  if (value == null) return null;
  return new Time(value.hour, value.minute, value.second).toString();
}

/**
 * Whether the range runs past midnight, which happens when it starts later
 * than it ends.
 */
export function wrapsMidnight(value: TimeRangeValue): boolean {
  return value.from != null && value.to != null && value.from > value.to;
}

/**
 * A pair of optional time-of-day fields (From and To), both inclusive. When
 * From is later than To the range wraps past midnight.
 */
export default function TimeRangeInput({
  label = "Time of day",
  value,
  onChange,
  isDisabled = false,
}: {
  label?: string;
  value: TimeRangeValue;
  onChange: (value: TimeRangeValue) => void;
  isDisabled?: boolean;
}) {
  const hasValue = !!value.from || !!value.to;
  return (
    <div className="flex flex-col gap-1">
      <div
        role="group"
        aria-label={label}
        className={classNames(
          "inline-flex flex-row gap-2 items-center py-2 px-3 w-fit",
          BORDER_STYLE,
          BACKGROUND_STYLE,
          TEXT_STYLE,
          "focus-within:ring-4 focus-within:ring-emerald-500/50",
          { "opacity-60": isDisabled },
        )}
      >
        <TimeIcon className="w-5 h-5 text-stone-500" aria-hidden="true" />
        <SegmentedTimeField
          label={`${label} from`}
          value={toTime(value.from)}
          onChange={(next) => onChange({ ...value, from: toString(next) })}
          isDisabled={isDisabled}
        />
        <span aria-hidden="true" className="text-stone-500">
          –
        </span>
        <SegmentedTimeField
          label={`${label} to`}
          value={toTime(value.to)}
          onChange={(next) => onChange({ ...value, to: toString(next) })}
          isDisabled={isDisabled}
        />
        {hasValue && !isDisabled && (
          <button
            type="button"
            aria-label={`Clear ${label.toLowerCase()}`}
            className="text-stone-500 hover:text-stone-800 dark:hover:text-stone-200"
            onClick={() => onChange({ from: null, to: null })}
          >
            <CloseIcon className="w-4 h-4" />
          </button>
        )}
      </div>
      {wrapsMidnight(value) && (
        <p className={`text-xs italic ${FLOATING_TEXT_SECONDARY}`}>
          This range wraps past midnight.
        </p>
      )}
    </div>
  );
}
