# Backend

Python backend (FastAPI, SQLAlchemy, Alembic) in `back/src/whombat/`, managed with `uv`.
Run commands from `back/` or through the root `just` recipes.

## Checks

- `just check` runs lint, format check, types, and pytest with coverage.
- Build the docs with `just build-docs`; the Reference pages need every mkdocstrings cross-reference to resolve.

## Skills

Load the skills that match your task.
They hold the backend rules.

- `whombat-backend-architecture`: where code belongs and how the Python API, routes, and frontend relate.
- `whombat-backend`: add or change a backend feature end to end.
- `whombat-db`: database queries, method names, and exceptions.
- `whombat-rest-api`: REST routes, authorization, and error mapping.
- `whombat-logging`: operational logging.
- `whombat-migration`: database schema changes with Alembic.
- `whombat-storage`: dataset storage, credentials, and new storage types.
- `whombat-testing`, `whombat-code-style`, `whombat-docs`: tests, code style, and documentation.
