---
name: whombat-frontend
description: Use when building or changing Whombat frontend UI under front/, including pages, forms, search fields, filters, tables, and asynchronous result lists.
---

# Whombat frontend

The frontend is Next.js, React, TypeScript, Tailwind, TanStack Query, and zod, managed with `pnpm` from `front/`.

## Find the existing pattern first

- Inspect nearby pages, components, hooks, and stories before choosing an implementation.
  Reuse existing form, input, search, filter, query, and loading utilities (look for `useFilter`, `useDebounce`, `useDebounceSubmit`) over adding a parallel pattern.
- Keep page composition and data orchestration in `front/src/app`.
  Keep reusable presentational components in `front/src/lib/components`, grouped by domain.
- REST calls go through `front/src/lib/api/`; their types and zod schemas live in `front/src/lib/types/` and `front/src/lib/schemas/`.
  Keep them in step with the backend schemas.
- Add a Storybook story with mock data and no live API for each new reusable component.

## Surfaces and text colors

- Everything that floats over the page (menus, dropdowns, dialogs, and cards stacked on them) uses the one `FLOATING_SURFACE` from `ui/surfaces.ts`.
  Don't give a stacked card its own background: the shadow and ring show what is in front, and in dark mode a layer is never darker than the one behind it.
- Text colors are named by role, not copied as classes: `TEXT_PRIMARY` for titles and option labels, `TEXT_SECONDARY` for descriptions and hints on the page.
  Inside a `FLOATING_SURFACE` use `FLOATING_TEXT_SECONDARY`, because the surface is lighter in dark mode and `stone-400` falls below the 4.5:1 contrast.
- Check the contrast of any new text and surface pair in both themes.

## Buttons, menus, and tooltips

- Every button that opens a menu or dialog has an icon and a tooltip saying what it does.
  Reuse `ui/MenuButton` (a button with a card menu below it) before writing a new popover button.
- Use the `text` button mode (`<Button mode="text">`) for secondary actions that don't need attention, such as toggles, direction choices, and "reshuffle".
  Keep the filled mode for the one main action of a form or dialog.
- Tooltips use the shared `ui/Tooltip` with `placement="bottom"` and the default offset, so they sit below the element at the same distance everywhere.
  Don't pass another placement or offset unless the element sits at the bottom edge of the screen.
  Hide the tooltip while the element's own menu is open.
- A pop-up inside a menu, such as a calendar, uses `<Popover inline>` so it renders inside the menu. A floating panel takes the focus out of the menu, which then closes.

## Forms and search

- A search field that triggers API requests is debounced by default (commonly 300 ms).
  Show the typed value immediately; debounce only the query value.
- Clear and reset actions respond immediately.
- Distinguish the initial load from a background refresh: keep previous results visible and show a small accessible status while the new query is in flight.
- Use the shared input components, keep keyboard and screen-reader support, and show validation errors at the user-facing boundary.

## Tests and checks

- Put `*.test.ts(x)` beside the code.
  Test observable behavior (rapid typing sends only the final query, old results stay visible while loading, empty and error states), not internals.
- Run `cd front && pnpm run format && pnpm run lint && pnpm run lint-tsc && pnpm run test`, or `just check-front` from the root.
- For end-to-end flows use `pnpm run test:e2e` (needs Playwright Chromium and the backend; see `front/scripts/test-e2e.mjs`).
- Check the layout against nearby pages at narrow and wide viewports.
  To see it working, run `just dev-back` and `just dev-front`.
