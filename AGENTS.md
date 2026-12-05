# Project principles

- The Python API and web app define Whombat's supported user behavior.
- Test intended behavior through the Python API and web app, with assertions about observable results and meaningful failures. Don't test implementation details.
- Keep operational logging in REST API routes, not in lower-level Python API registration methods; return structured results to Python callers instead.
- Python API `create` raises for duplicate identities; `get_or_create` returns the existing object or creates one.

## Documentation

- Write for people. Open each page or major section with a few sentences that explain why the topic matters and what the reader will understand or be able to do.
- Use plain, simple language. Choose higher-level explanations before implementation detail; use technical terms when they add precision, and explain them for readers who may not know them. Be precise without becoming pedantic or telegraphic. Keep prose concise while giving readers enough context to follow the idea.
- Match the level of detail to the section's purpose. Keep section introductions broad enough to orient readers to the whole section; use specific examples to make ideas concrete without defining the section too narrowly.
- Make each page self-contained. Introduce concepts and code names where they first matter: explain what they do, why they matter here, and who uses them when that affects the reader. Link to related pages for details.
- Link mentions of functions, classes, and methods to their reference entries using mkdocstrings cross-references, such as `` [`Object`][full.path.Object] ``. When a name appears several times close together, such as in one paragraph, link the first mention.
- Match the audience to the section:
  - The User Guide serves Whombat users, especially bioacousticians preparing data for annotation. Explain how to complete their work without exposing internal implementation details.
  - The Developer Guide serves computational ecologists who know some Python and want to use the Python API or contribute to Whombat. Assume they are new to the codebase and may have limited Python experience; explain the concepts and steps they need to get started.
  - The Reference serves developers consuming the code. Keep it precise and simple, and explain concepts instead of compressing them into terse descriptions.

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

Tasks for this repo live in GitHub Issues. Use the `gh` CLI to find, inspect, and update them. See `docs/agents/issue-tracker.md`.

### Triage labels

Use `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Use the single-context layout. See `docs/agents/domain.md`.
