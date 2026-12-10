---
name: whombat-rest-api
description: Use when adding or changing Whombat REST routes under back/src/whombat/routes, including authorization, request handling, error status codes, and committing writes.
---

# Whombat REST routes

Routes expose Python API operations over HTTP for the web app.
A route handles what is specific to HTTP and calls the Python API for everything else, so scripts and the web app share the same behavior.
See `docs/adr/0002-separate-rest-handling-from-python-api.md`.

## What a route does

1. **Authorize.**
   Every protected route declares its authorization explicitly with the dependencies in `routes/dependencies`; the Python API does not enforce REST permissions.
   Copy how neighbouring routes do it.
   Every router except the public ones is included on `protected_router` in `routes/__init__.py`, which requires an active user; new routers go there by default.
   Only the health check, the auth routes, and first-user setup are public.
   Add a route to the public list only on purpose, and update `PUBLIC_ROUTES` in `tests/test_routers/test_authentication_required.py`, which fails when a route answers anonymous requests.
   Routes that need more than a signed-in user, such as admin routes, still declare that explicitly.
2. **Take validated input.**
   Use Pydantic schemas from `schemas/` for bodies and filters from `filters/` for list queries.
   Validation lives in schemas, not in the handler.
3. **Call the Python API.**
   Do not write reusable queries in the route.
   A query specific to one endpoint may stay local.
4. **Commit writes.**
   Routes call `await session.commit()` after a successful write.
5. **Log.**
   Report results through the logger in the route; see `whombat-logging`.
6. **Return a schema.**
   Set `response_model` and return schema objects, never secrets such as storage credentials.

## Lists

List endpoints take `limit`, `offset`, and `sort_by`, call `get_many`, and return `schemas.Page` with the items and total.
Follow `routes/tags.py`.

## Errors

Shared handlers in `system/app/error_handlers.py` already map:

| Exception | Status |
| --- | --- |
| Request validation error | 422 |
| `NotFoundError` | 404 |
| `DuplicateObjectError`, `DataIntegrityError` | 409 |
| `DataFormatError` | 400 |

Let these propagate.
Raise `HTTPException` only for cases the handlers don't cover, such as a storage that denies access (403) or is unavailable (503), and chain the original error with `from error`.

## Registering

Add the router to `routes/__init__.py`.
If the browser uses the endpoint, update the frontend client (`whombat-frontend-architecture`).

## Tests

Use the `client` and `cookies` fixtures from `tests/test_routers/conftest.py` and assert on HTTP responses; see `whombat-testing`.
