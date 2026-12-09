---
name: whombat-migration
description: Use when a change alters the Whombat database schema, such as a new table, column, index, or constraint, or when resolving Alembic migration heads after a merge.
---

# Whombat database migrations

Whombat ships to users who upgrade existing databases, so a schema change is only complete with a migration that upgrades their data safely.
Migrations live in `back/src/whombat/migrations/versions/` and run automatically at startup.

## Steps

1. Change the model in `back/src/whombat/models/`.

2. Create the revision from `back/` against a scratch data directory.
   Whombat reads its database URL from its settings, which it saves to `settings.json` in the data directory on first use.
   Set `WHOMBAT_DATA_DIR` to an empty temporary directory so the settings file and database both stay out of your real data (and never use `back/whombat.db`).
   Bring that database to the current head, then generate the revision:

   ```bash
   export WHOMBAT_DATA_DIR=$(mktemp -d)
   uv run alembic upgrade head
   uv run alembic revision --autogenerate -m "add thing"
   ```

   Delete the scratch directory when you are done.

3. Read the generated file.
   Autogenerate misses data backfills, server defaults, and SQLite limitations, so edit it by hand.
   Use batch operations for SQLite-incompatible alterations, and write backfills for existing rows.

4. Keep the docstring header (`Revision ID`, `Revises`) and write a real `downgrade()`.

5. Make sure there is exactly one head: `uv run alembic heads`.
   After merging `dev`, two heads mean the later migration must be re-pointed at the other's revision.

6. Never edit a migration already merged to `dev` or `main`; add a new one.

## Tests

- Migration tests live in `back/tests/test_database/test_migrations/`; read `test_alembic_chain.py`, `test_database_lifecycle.py`, and an existing revision test such as `test_2579e911fbdb.py` for the pattern.
- Add a revision test when the migration moves or transforms existing data.
  A plain additive column needs only the chain tests.
- Run `cd back && uv run pytest tests/test_database -n auto`.

## Merge danger

State in the PR whether the change is one-way (data transformed or dropped) or two-way, and which users are affected.
The PR template asks for this.
