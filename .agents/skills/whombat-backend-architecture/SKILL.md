---
name: whombat-backend-architecture
description: Use when deciding where backend code belongs or how backend layers interact, such as adding a module, moving logic between the Python API and REST routes, or exposing backend changes to the frontend.
---

# Whombat backend architecture

The backend serves two kinds of callers: Python scripts that use the Python API directly, and the web app, which reaches the same operations through REST routes.
Keeping behavior in one place stops the two from drifting apart.
The decision is recorded in `docs/adr/0002-separate-rest-handling-from-python-api.md`.

## Layout

The package is `back/src/whombat/`.

| Folder | Holds |
| --- | --- |
| `models/` | SQLAlchemy tables |
| `schemas/` | Pydantic schemas: request validation and the objects the API returns |
| `api/` | The Python API: reusable data operations and database queries |
| `filters/` | Query filters used by list operations |
| `routes/` | REST handlers: HTTP only |
| `core/` | Audio, storage, encryption, spectrograms, and other code with no database or HTTP knowledge |
| `system/` | App creation, settings, and database setup |
| `migrations/versions/` | Alembic revisions |
| `cli/` | Command line entry points |

## Boundaries

- The Python API owns data operations and reusable queries.
  It returns schemas and structured results, and it does not enforce REST permissions or log operations.
- Routes authorize, validate through schemas, call the Python API, and map results and errors to HTTP.
  Route-local queries are fine only when one endpoint needs them; move them into the API once they become reusable.
- Request validation belongs in schemas, not in routes.
- Reuse the existing helpers (`api.common.BaseAPI`, `filters.base.Filter`) before adding a parallel pattern.

## Ripple effects of a change

- A schema the browser consumes also changes `front/src/lib/schemas/`, `types/`, and `api/`; see `whombat-frontend-architecture`.
- A table change needs a migration; see `whombat-migration`.
- A new public Python API object needs a Reference entry; see `whombat-docs`.

## Related skills

`whombat-backend` (workflow for a new operation), `whombat-db` (queries and exceptions), `whombat-rest-api` (routes), `whombat-logging`, `whombat-storage`.
