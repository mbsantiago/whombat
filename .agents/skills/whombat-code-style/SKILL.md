---
name: whombat-code-style
description: Use when writing, editing, or reviewing Whombat Python or TypeScript code, including function structure, comments, docstrings, and formatting.
---

# Whombat code style

Readable code keeps the main path flat and each step easy to name.
Apply these when writing new code and when reviewing a diff.

## Structure

- Prefer guard clauses with early `return` or `continue` to keep the main path flat.
- Use blank lines to separate logical steps within a function.
- Extract a named helper when it makes a logical step clearer.
- Use comments sparingly.
  A short comment can explain the purpose of a block that reads well inline.

## Python

- Use NumPy-style (numpydoc) docstrings, with `Parameters`, `Returns`, and `Raises` where relevant.
- Ruff enforces 79-column lines, import order, and docstring rules; `ty` checks types.
  Target Python 3.12+ syntax.
- Fix style with `cd back && just fix && just format`; verify with `just check-back` from the root.

## TypeScript

- Formatting and linting run through `vp`: `cd front && pnpm run format && pnpm run lint:fix`.
- Keep `pnpm run lint-tsc` (`tsc --noEmit`) clean.
