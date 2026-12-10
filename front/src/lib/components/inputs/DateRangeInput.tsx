import {
  type CalendarDate,
  type DateValue,
  createCalendar,
  getWeeksInMonth,
  isSameDay,
  parseDate,
  toCalendarDate,
} from "@internationalized/date";
import classNames from "classnames";
import { useRef } from "react";
import {
  useButton,
  useCalendarCell,
  useCalendarGrid,
  useLocale,
  useRangeCalendar,
} from "react-aria";
import { type RangeCalendarState, useRangeCalendarState } from "react-stately";

import {
  CloseIcon,
  DateIcon,
  FirstIcon,
  LastIcon,
} from "@/lib/components/icons";
import Popover from "@/lib/components/ui/Popover";

import { SegmentedDateField } from "./FieldSegments";
import { BACKGROUND_STYLE, BORDER_STYLE, TEXT_STYLE } from "./styles";

/** A calendar-date range. Each end is optional and inclusive. */
export type DateRangeValue = {
  /** Start of the range as `YYYY-MM-DD`, or empty for no lower bound. */
  from?: string | null;
  /** End of the range as `YYYY-MM-DD`, or empty for no upper bound. */
  to?: string | null;
};

type RangeValue<T> = { start: T; end: T };

function toDate(value: string | null | undefined): CalendarDate | null {
  if (!value) return null;
  try {
    return parseDate(value);
  } catch {
    return null;
  }
}

function toString(value: DateValue | null): string | null {
  return value == null ? null : toCalendarDate(value).toString();
}

function NavButton({
  label,
  onPress,
  isDisabled,
  children,
}: {
  label: string;
  onPress: () => void;
  isDisabled?: boolean;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLButtonElement>(null);
  const { buttonProps } = useButton(
    { "aria-label": label, onPress, isDisabled },
    ref,
  );
  return (
    <button
      {...buttonProps}
      ref={ref}
      className="p-1 rounded-sm hover:bg-stone-200 disabled:opacity-40 dark:hover:bg-stone-600"
    >
      {children}
    </button>
  );
}

function Cell({
  state,
  date,
}: {
  state: RangeCalendarState;
  date: CalendarDate;
}) {
  const ref = useRef<HTMLButtonElement>(null);
  const {
    cellProps,
    buttonProps,
    isSelected,
    isOutsideVisibleRange,
    isDisabled,
    formattedDate,
  } = useCalendarCell({ date }, state, ref);
  const range = state.highlightedRange;
  const isStart = range != null && isSameDay(date, range.start);
  const isEnd = range != null && isSameDay(date, range.end);
  return (
    <td {...cellProps} className="p-0">
      <button
        {...buttonProps}
        ref={ref}
        hidden={isOutsideVisibleRange}
        className={classNames(
          "w-full h-9 text-sm outline-hidden focus-visible:ring-2 focus-visible:ring-emerald-500",
          {
            "rounded-sm": !isSelected,
            "bg-emerald-200 dark:bg-emerald-800": isSelected,
            "bg-emerald-500 text-stone-50 dark:bg-emerald-600":
              isStart || isEnd,
            "rounded-l-lg": isStart,
            "rounded-r-lg": isEnd,
            "text-stone-400 dark:text-stone-600": isDisabled,
            "hover:bg-stone-200 dark:hover:bg-stone-600":
              !isSelected && !isDisabled,
          },
        )}
      >
        {formattedDate}
      </button>
    </td>
  );
}

function RangeCalendar({
  value,
  onChange,
}: {
  value: RangeValue<DateValue> | null;
  onChange: (value: RangeValue<DateValue>) => void;
}) {
  const { locale } = useLocale();
  const ref = useRef<HTMLDivElement>(null);
  const state = useRangeCalendarState({
    value,
    onChange,
    locale,
    createCalendar,
  });
  const { calendarProps, prevButtonProps, nextButtonProps, title } =
    useRangeCalendar({}, state, ref);
  const { gridProps, headerProps, weekDays } = useCalendarGrid({}, state);
  const weeks = getWeeksInMonth(state.visibleRange.start, locale);

  return (
    <div
      {...calendarProps}
      ref={ref}
      className="p-3 rounded-lg shadow-lg bg-stone-50 text-stone-700 ring-1 ring-stone-900/10 dark:bg-stone-700 dark:text-stone-300 dark:ring-stone-600"
    >
      <div className="flex flex-row justify-between items-center mb-2">
        <NavButton
          label={prevButtonProps["aria-label"] ?? "Previous"}
          onPress={() => state.focusPreviousPage()}
          isDisabled={prevButtonProps.isDisabled}
        >
          <FirstIcon className="w-4 h-4" />
        </NavButton>
        <h2 className="text-sm font-medium">{title}</h2>
        <NavButton
          label={nextButtonProps["aria-label"] ?? "Next"}
          onPress={() => state.focusNextPage()}
          isDisabled={nextButtonProps.isDisabled}
        >
          <LastIcon className="w-4 h-4" />
        </NavButton>
      </div>
      <table {...gridProps} className="w-full border-collapse">
        <thead {...headerProps}>
          <tr>
            {weekDays.map((day, index) => (
              <th
                key={index}
                className="text-xs font-normal text-stone-500 h-8"
              >
                {day}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: weeks }, (_, weekIndex) => (
            <tr key={weekIndex}>
              {state
                .getDatesInWeek(weekIndex)
                .map((date, index) =>
                  date ? (
                    <Cell key={index} state={state} date={date} />
                  ) : (
                    <td key={index} />
                  ),
                )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * A pair of optional date fields (From and To), both inclusive, with a popover
 * calendar to pick the whole range at once.
 */
export default function DateRangeInput({
  label = "Date range",
  value,
  onChange,
  isDisabled = false,
}: {
  label?: string;
  value: DateRangeValue;
  onChange: (value: DateRangeValue) => void;
  isDisabled?: boolean;
}) {
  const from = toDate(value.from);
  const to = toDate(value.to);
  const hasValue = from != null || to != null;
  return (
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
      {isDisabled ? (
        <DateIcon className="w-5 h-5 text-stone-500" aria-hidden="true" />
      ) : (
        <Popover
          inline
          placement="bottom-start"
          offset={16}
          button={
            <button
              type="button"
              aria-label={`Pick ${label.toLowerCase()} from a calendar`}
              className="text-stone-500 hover:text-stone-800 dark:hover:text-stone-200"
            >
              <DateIcon className="w-5 h-5" />
            </button>
          }
        >
          {({ close }) => (
            <RangeCalendar
              value={
                from != null && to != null ? { start: from, end: to } : null
              }
              onChange={(range) => {
                onChange({
                  from: toString(range.start),
                  to: toString(range.end),
                });
                close();
              }}
            />
          )}
        </Popover>
      )}
      <SegmentedDateField
        label={`${label} from`}
        value={from}
        onChange={(next) => onChange({ ...value, from: toString(next) })}
        isDisabled={isDisabled}
      />
      <span aria-hidden="true" className="text-stone-500">
        –
      </span>
      <SegmentedDateField
        label={`${label} to`}
        value={to}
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
  );
}
