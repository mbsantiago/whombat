/** Drop the seconds from a `HH:MM:SS` time when they are zero. */
function shortTime(value: string): string {
  return value.endsWith(":00") && value.length === 8
    ? value.slice(0, 5)
    : value;
}

/**
 * Describe an inclusive range whose ends are both optional, for filter badges.
 *
 * Returns `null` when neither end is set.
 */
export function describeRange(
  range: { ge?: string; le?: string } | undefined,
  { time = false }: { time?: boolean } = {},
): string | null {
  if (range == null) return null;
  const format = time ? shortTime : (value: string) => value;
  const { ge, le } = range;
  if (ge && le) {
    const wraps = time && ge > le;
    return `${format(ge)} – ${format(le)}${wraps ? " (past midnight)" : ""}`;
  }
  if (ge) return `from ${format(ge)}`;
  if (le) return `until ${format(le)}`;
  return null;
}
