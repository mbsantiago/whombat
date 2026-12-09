---
name: whombat-pr
description: Use when finishing a Whombat change, to self-review the diff, run the right checks, and write a pull request description that follows the repository template.
---

# Preparing a Whombat pull request

## 1. Scope the change

- `git status` and `git diff dev...HEAD`.
  Confirm only intended files changed and no local artifacts are included (`back/whombat.db`, `back/coverage.xml`, `back/site/`, `.env`, Playwright or Storybook output).
- If the diff mixes unrelated changes, split it into separate commits or PRs.

## 2. Run checks for what changed

| Changed | Run |
| --- | --- |
| `back/` | `just check-back` |
| `front/` | `just check-front` |
| Migrations | `cd back && uv run pytest tests/test_database -n auto` |
| Docs | `cd back && just build-docs` |
| Storage / S3 code | `cd back && just test-s3-integration` |
| Both sides | `just check` |

Fix failures rather than skipping them.
If something cannot run in this environment, say so in the PR.

## 3. Self-review

- Are tests about observable behavior, one behavior each, and not about implementation details?
- Do routes only authorize, validate, call the API, and map to HTTP?
  Is logging in routes only?
- Are docs, glossary terms, and `front/` types updated where the change reaches them?
- Does any new code echo secrets, hard-code POSIX paths, or break on Windows?

## 4. Commit and open the PR

- Conventional commit messages (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`).
- Push the branch and open the PR against `dev` with `gh pr create --base dev`.
  Fill `.github/pull_request_template.md` completely:
  - **Motivation** and **Summary** in plain language, focused on what people can now do.
  - **Evidence** with real before/after and the exact check commands and results.
  - **Merge Danger**: Door (two-way or one-way) and Blast Radius.
    Call out migrations and anything a rollback will not undo.
- Link the issue with `Closes #N` when one exists.
  Do not merge the PR yourself.
