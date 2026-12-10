import {
  type CalendarDate,
  type Time,
  createCalendar,
} from "@internationalized/date";
import classNames from "classnames";
import { useRef } from "react";
import {
  useDateField,
  useDateSegment,
  useLocale,
  useTimeField,
} from "react-aria";
import {
  type DateFieldState,
  type DateSegment,
  type TimeFieldState,
  useDateFieldState,
  useTimeFieldState,
} from "react-stately";

function Segment({
  segment,
  state,
}: {
  segment: DateSegment;
  state: DateFieldState | TimeFieldState;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const { segmentProps } = useDateSegment(segment, state, ref);
  return (
    <div
      {...segmentProps}
      ref={ref}
      className={classNames(
        "px-0.5 rounded-sm tabular-nums outline-hidden",
        "focus:bg-emerald-300 focus:text-stone-900 dark:focus:bg-emerald-600 dark:focus:text-stone-100",
        {
          "text-stone-500 italic": segment.isPlaceholder,
          "text-stone-500": !segment.isEditable,
        },
      )}
    >
      {segment.text}
    </div>
  );
}

/**
 * A date field made of editable segments (day, month, year). The value is
 * `null` until every segment has been filled in.
 */
export function SegmentedDateField({
  label,
  value,
  onChange,
  isDisabled,
}: {
  label: string;
  value: CalendarDate | null;
  onChange: (value: CalendarDate | null) => void;
  isDisabled?: boolean;
}) {
  const { locale } = useLocale();
  const ref = useRef<HTMLDivElement>(null);
  const state = useDateFieldState({
    value,
    onChange: (next) => onChange(next as CalendarDate | null),
    locale,
    createCalendar,
    granularity: "day",
    isDisabled,
  });
  const { fieldProps } = useDateField({ "aria-label": label }, state, ref);
  return (
    <div {...fieldProps} ref={ref} className="flex flex-row text-sm">
      {state.segments.map((segment, index) => (
        <Segment key={index} segment={segment} state={state} />
      ))}
    </div>
  );
}

/**
 * A time field made of editable segments (hours, minutes). The value is
 * `null` until every segment has been filled in.
 */
export function SegmentedTimeField({
  label,
  value,
  onChange,
  isDisabled,
}: {
  label: string;
  value: Time | null;
  onChange: (value: Time | null) => void;
  isDisabled?: boolean;
}) {
  const { locale } = useLocale();
  const ref = useRef<HTMLDivElement>(null);
  const state = useTimeFieldState({
    value,
    onChange: (next) => onChange(next),
    locale,
    granularity: "minute",
    isDisabled,
  });
  const { fieldProps } = useTimeField({ "aria-label": label }, state, ref);
  return (
    <div {...fieldProps} ref={ref} className="flex flex-row text-sm">
      {state.segments.map((segment, index) => (
        <Segment key={index} segment={segment} state={state} />
      ))}
    </div>
  );
}
