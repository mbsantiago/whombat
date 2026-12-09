---
name: whombat-logging
description: Use when adding, moving, or reviewing logging in the Whombat backend, including how routes report the results of Python API operations.
---

# Whombat logging

Operational logging tells an administrator what happened during a request, such as an import that skipped files.
Whombat records it in REST routes.
The Python API stays quiet so scripts that call it decide for themselves what to show.

## Rules

- Log in routes, not in Python API methods.
  A lower-level method that registers or imports data returns a structured result, such as a registration report with counts and failures, and the route logs that result.
- Create the logger once per module with `logger = logging.getLogger(__name__)`.
- Log summaries at `warning` when something failed, with counts.
  Log per-item detail at `info`.
- Use lazy formatting (`logger.warning("%d failed", count)`), not f-strings.
- Never log secrets such as storage credentials, passwords, or tokens.
  Keep file locators and names, which help administrators, but not the credentials used to reach them.

## Example

`routes/datasets.py` calls `api.datasets.create_and_register_recordings`, commits, then passes the returned report to `_log_dataset_report`.
Follow that shape: do the work, commit, log the report.

Some older import code under `api/io/` logs from the API layer.
Don't copy that; return the information in the result instead.

## Related skills

`whombat-rest-api` for route structure and `whombat-backend` for returning structured results.
