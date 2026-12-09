---
name: whombat-frontend-architecture
description: Use when deciding where frontend code belongs in Whombat's front/ app, such as adding a page, a reusable component, an API client function, or a schema that mirrors a backend change.
---

# Whombat frontend architecture

The frontend is a Next.js app that talks to the backend over REST.
Keeping pages, reusable components, and the API client apart makes components easy to reuse and test without a live backend.
For how to build the UI itself, use `whombat-frontend`.

## Where code goes

| Path | Holds |
| --- | --- |
| `src/app/` | Pages, layouts, and data orchestration |
| `src/lib/components/` | Reusable presentational components, grouped by domain (`datasets`, `recordings`, …) |
| `src/lib/api/` | The REST client, one module per backend resource |
| `src/lib/schemas/` | zod schemas for forms and responses |
| `src/lib/types/` | TypeScript types |
| `src/lib/hooks/` | Reusable hooks |
| `src/app/(base)/` | Authenticated page routes |

## Rules

- Pages fetch and compose; components in `lib/components` receive data and callbacks as props.
- Each new reusable component gets a Storybook story with mock data and no live API, and a test beside it when it has behavior worth testing.
- Reuse existing form, input, search, filter, and query utilities before adding a parallel one.

## Staying in step with the backend

When a backend schema or route changes, update the matching module in `src/lib/api/`, the types in `src/lib/types/`, and the zod schemas in `src/lib/schemas/` together.
The backend side is in `whombat-backend-architecture`.

## Checks

`just check-front` runs the format check, lint, `tsc --noEmit`, and vitest.
