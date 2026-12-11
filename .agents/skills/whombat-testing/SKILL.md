---
name: whombat-testing
description: Use when adding, changing, or reviewing Whombat tests, including backend pytest suites, router tests, migration tests, frontend vitest tests, and Playwright end-to-end tests.
---

# Whombat testing

Tests protect the behavior people rely on.
They run in CI on Linux, macOS, and Windows, so weigh each test's value against its runtime and maintenance cost.

## What to test

- The Python API and web app define Whombat's supported user behavior.
  Test intended behavior through them, with assertions about observable results and meaningful failures.
  Don't test implementation details.
- Keep tests focused on the contracts users rely on.
  Add lower-level tests when a lower-level API is itself a supported contract.
- Test behavior Whombat introduces, including its integration choices; rely on built-in and third-party libraries' own tests for their behavior.
- Add tests that protect meaningful behavior or regressions.

## Shape of a test

- Test one behavior per test.
  If the test name joins two outcomes with "and," split them into separate tests by default.
  Keep assertions together when they verify the same outcome.
- Name the test for the behavior, not the function under test.
- Group unit tests in a class per function or method (for example `class TestCreate:`), so a test file stays organized as it grows.

## Backend (`back/tests/`)

- Tests mirror the source layout (`test_api/`, `test_routers/`, `test_core/`, `test_database/`, …) and share fixtures from `tests/conftest.py`.
- Python API tests call `whombat.api` directly.
  Router tests use the `client` and `cookies` fixtures and assert on HTTP responses.
  The `client` fixture shares one FastAPI app per pytest worker, because building the app (the dependency graph of every route) costs more than most router tests.
  Each test refreshes the app's shared `Settings` from the per-test `settings` fixture, so paths, the database, and settings read at request time are isolated per test.
  Anything wired in when the app is built is not: middleware, monitoring, and router or plugin setup that reads a setting.
  A test that needs a different build-time setting must build its own app and override `client`, as `tests/test_routers/test_query_monitoring.py` does with `create_app(settings)`.
- Migration tests live in `tests/test_database/test_migrations/`; see the `whombat-migration` skill.
- S3 integration tests (Moto) carry the `s3_integration` marker and run only with `cd back && just test-s3-integration`.
- Avoid hard-coded POSIX paths and database file handles that stay open; both fail on Windows.
- Run one file with `cd back && uv run pytest tests/test_api/test_tags.py`; run everything with `just test-back`.

## Frontend (`front/`)

- Unit and component tests sit beside the code as `*.test.ts(x)` and run with vitest (`just test-front`).
  Assert on what users see and do.
- Reusable components also get a Storybook story with mock data.
- End-to-end flows use Playwright: `cd front && pnpm run test:e2e`.
