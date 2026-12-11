/**
 * The surface of everything that floats over the page: menus, dropdowns and
 * the cards stacked on them. They all share one color, and the shadow and the
 * ring show what is in front, so there are never more shades than needed.
 */
export const FLOATING_SURFACE =
  "rounded-lg shadow-lg ring-1 bg-stone-50 text-stone-700 ring-stone-900/10 dark:bg-stone-700 dark:text-stone-300 dark:ring-stone-500";

/** Titles and the main text of an option: the first thing to read on a surface. */
export const TEXT_PRIMARY = "text-stone-900 dark:text-stone-100";

/** Descriptions, hints and section headers on the page, which support the primary text. */
export const TEXT_SECONDARY = "text-stone-600 dark:text-stone-400";

/**
 * The same, on a `FLOATING_SURFACE`. The dark surface is lighter than the page,
 * so the text needs to be brighter to keep a contrast of at least 4.5:1.
 */
export const FLOATING_TEXT_SECONDARY = "text-stone-600 dark:text-stone-300";
