# Project principles

- The Python API and web app define Whombat's supported user behavior.
- Test intended behavior through the Python API and web app, with assertions about observable results and meaningful failures. Don't test implementation details.
- Keep operational logging in REST API routes, not in lower-level Python API registration methods; return structured results to Python callers instead.
- Python API `create` raises for duplicate identities; `get_or_create` returns the existing object or creates one.

## Code style

- Prefer guard clauses with early `return` or `continue` to keep the main path flat.
- Use blank lines to separate logical steps within a function.
- Extract a named helper when it makes a logical step clearer.
- Use comments sparingly. A short comment can explain the purpose of a block that reads well inline.
- Use NumPy-style (numpydoc) docstrings for Python code.

## Testing rules

- Test one behavior per test. If the test name joins two outcomes with “and,” split them into separate tests by default. Keep assertions together when they verify the same outcome.
- Keep tests focused on the contracts users rely on. Add lower-level tests when a lower-level API is itself a supported contract.
- Test behavior Whombat introduces, including its integration choices; rely on built-in and third-party libraries' own tests for their behavior.
- Add tests that protect meaningful behavior or regressions; weigh their value against runtime and maintenance cost.
- Keep operational logging in REST API routes, not in lower-level Python API registration methods; return structured results to Python callers instead.

## Agent skills

### Issue tracker

Tasks for this repo live in Aven. Use the `aven` CLI to find, inspect, and update them. See `docs/agents/issue-tracker.md`.

### Triage labels

Use `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Use the single-context layout. See `docs/agents/domain.md`.
