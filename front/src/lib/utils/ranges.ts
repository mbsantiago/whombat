/** Drop the seconds from a `HH:MM:SS` time when they are zero. */
function shortTime(value: string): string {
  return value.endsWith(":00") && value.length === 8
    ? value.slice(0, 5)
    : value;
}

/** A `YYYY-MM-DD` date as a short readable date, e.g. "1 Oct 2024". */
function shortDate(value: string, locale?: string): string {
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) return value;
  return new Date(year, month - 1, day).toLocaleDateString(locale, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/**
 * Describe an inclusive range whose ends are both optional, for filter chips.
 *
 * Dates are written as short readable dates and times without zero seconds.
 * Returns `null` when neither end is set.
 */
export function describeRange(
  range: { ge?: string; le?: string } | undefined,
  { time = false, locale }: { time?: boolean; locale?: string } = {},
): string | null {
  if (range == null) return null;
  const format = time ? shortTime : (value: string) => shortDate(value, locale);
  const { ge, le } = range;
  if (ge && le) {
    const wraps = time && ge > le;
    return `${format(ge)} – ${format(le)}${wraps ? " (past midnight)" : ""}`;
  }
  if (ge) return `from ${format(ge)}`;
  if (le) return `until ${format(le)}`;
  return null;
}

function isoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** The range of dates from `days` days ago until today, both inclusive. */
export function lastDays(
  days: number,
  today: Date = new Date(),
): { ge: string; le: string } {
  const start = new Date(today);
  start.setDate(start.getDate() - days);
  return { ge: isoDate(start), le: isoDate(today) };
}

/** Quick choices for the time-of-day filter. */
export const TIME_OF_DAY_PRESETS: {
  label: string;
  ge: string;
  le: string;
}[] = [
  { label: "Dawn", ge: "04:00:00", le: "08:00:00" },
  { label: "Daytime", ge: "06:00:00", le: "18:00:00" },
  { label: "Dusk", ge: "16:00:00", le: "20:00:00" },
  { label: "Night", ge: "18:00:00", le: "06:00:00" },
];

/** Quick choices for the recording date filter. */
export const DATE_PRESETS: { label: string; days: number }[] = [
  { label: "Last 7 days", days: 7 },
  { label: "Last 30 days", days: 30 },
  { label: "Last year", days: 365 },
];
