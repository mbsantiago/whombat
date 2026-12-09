# Whombat

Whombat is a web-based audio annotation tool for bioacoustics.
It organizes recordings and supports annotating and evaluating ML models.

- `back/` is the Python backend and `front/` is the Next.js frontend; each has its own `AGENTS.md` with area rules.
- Use the terms in `GLOSSARY.md`, and read the `docs/adr/` decisions that touch the area you change.
  If a concept is missing from the glossary, note the gap instead of inventing a synonym.

## Project skills

Skills in `.agents/skills/` hold the step-by-step guidance for recurring work.
Load the matching one before you start:

- `whombat-contribute`: start here for any feature or fix, from branch to pull request.
- `whombat-backend-architecture`, `whombat-frontend-architecture`: where code belongs.
- `whombat-backend`: add or change a backend feature end to end.
- `whombat-db`: database queries, method names, and exceptions.
- `whombat-rest-api`: REST routes, authorization, and error mapping.
- `whombat-logging`: operational logging.
- `whombat-migration`: change the database schema with Alembic.
- `whombat-storage`: dataset storage, credentials, and new storage types.
- `whombat-frontend`: build or change UI, forms, search, and lists.
- `whombat-code-style`: write or review Python or TypeScript code.
- `whombat-testing`: add, change, or review tests.
- `whombat-docs`: write or revise documentation pages, ADRs, and docstrings.
- `whombat-pr`: self-review, run checks, and prepare a pull request.

## Evolving this guidance

The `AGENTS.md` files and skills are not set in stone.
If a rule is outdated, unclear, or gets in the way for a good reason, propose an amendment in the same pull request, and explain why the change is needed.
Agents and contributors should follow the current guidance until it is changed, and flag what looks wrong rather than quietly working around it.

## Workflow

- Run `just check` (or `just check-back` / `just check-front`) before calling work done, and report the real result.
  CI also runs on Windows and macOS, so avoid hard-coded POSIX paths.
- `dev` is the integration branch and `main` the release branch.
  Branch from `dev` and open pull requests against `dev`.
- Use conventional commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`), one logical change each.
- Fill in `.github/pull_request_template.md` completely, including Evidence and Merge Danger.
  Say plainly when something was not run.
- Never commit local or generated artifacts (`back/whombat.db`, `.env`, coverage and Playwright output) or hand-edit lockfiles; change dependencies with `uv` and `pnpm`.
- Trust `pyproject.toml`, the `justfile`, and CI over older prose in `back/docs/`, and fix the doc when you notice it is stale.

## Agent skills

### Issue tracker

Tasks for this repo live in GitHub Issues.
Use the `gh` CLI to find, inspect, and update them.
See `docs/agents/issue-tracker.md`.

### Triage labels

Use `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`.
See `docs/agents/triage-labels.md`.

### Domain docs

Use the single-context layout.
See `docs/agents/domain.md`.
