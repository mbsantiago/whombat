# Separate REST concerns from Python operations

## Status

Accepted

## Date

2026-12-05

## Context

Whombat serves both Python callers, such as analysis scripts, and web clients.
The two interfaces need consistent data operations, but HTTP authentication, authorization, request and response handling, and status codes are specific to REST.
Duplicating database queries and workflows in route handlers risks making web behavior differ from the Python API; putting REST permissions in the Python API would also restrict scripts that use those operations directly.

## Decision

The Python API in `whombat.api` owns reusable data operations and workflows, including database queries.
The `routes/` package exposes those operations through HTTP and handles the REST-specific concerns.
A typical route authorizes the request, receives schema-validated input, calls a Python API operation, and translates its result or errors into an HTTP response.
Request validation belongs in schemas, and endpoint-specific authorization belongs in routes.
Route-local queries are appropriate when they are specific to one endpoint; reusable queries belong in the Python API.

## Consequences

- Python scripts can use meaningful data operations without inheriting REST endpoint permissions, and shared workflows stay consistent across interfaces.
- Route handlers stay focused on HTTP behavior, but must map Python API results and exceptions into suitable HTTP responses.
- Authorization remains an explicit responsibility of each protected route.
  Endpoint-specific queries may remain in routes, but should move to the Python API if they become reusable.
