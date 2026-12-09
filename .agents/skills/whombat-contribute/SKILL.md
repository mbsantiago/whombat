---
name: whombat-contribute
description: Use when starting any Whombat feature, fix, or other change, to follow the contribution steps from picking the work and creating a branch through checks and commits to handing off for a pull request.
---

# Contributing a change to Whombat

This is the path from an idea to a pull request.
Following it keeps changes small, checked, and easy to review.

## 1. Understand the task

- Start from a GitHub issue when one exists: `gh issue view <number>`.
  If the request is unclear, ask before building.
- Read the `AGENTS.md` of the area you will change (`back/` or `front/`) and load the skills it lists.
  The root `AGENTS.md` lists every skill.

## 2. Create a branch

- Branch from an up-to-date `dev`: `git switch dev && git pull`, then `git switch -c <type>/<short-summary>`.
- Use the same types as commits (`feat`, `fix`, `refactor`, `docs`, `test`) and a short kebab-case summary of the outcome, for example `fix/s3-listing-prefix` or `feat/dataset-export-progress`.
  Add the issue number when there is one, such as `fix/123-s3-listing-prefix`.
- One branch holds one logical change.
  Unrelated work goes on its own branch.

## 3. Set up once

- Have the tools in `mise.toml` available: `just install-tools` installs them with [mise](https://mise.jdx.dev), or install them yourself by any other means.
- Install dependencies with `just install`.
- Install the pre-commit hook with `just install-hooks`.
  On each commit it runs the Python formatter (Ruff) and the TypeScript formatter (`vp fmt`).
  If a hook reformats files, review the changes, stage them, and commit again.

## 4. Build the change

- Work in small steps, using the skills for the layers you touch (for example `whombat-backend`, `whombat-frontend`, `whombat-migration`).
- Write tests with the change, following `whombat-testing`, and keep to `whombat-code-style`.
- Run the automated checks as you go: `just check-back` and `just check-front`, or `just check` for both.
  Fix failures rather than working around them.
- Update documentation when behavior or public interfaces change (`whombat-docs`).

## 5. Commit

- Use conventional commit messages (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`), one logical change per commit.
- Keep generated and local files out of commits.

## 6. Hand off

When the work is ready, use `whombat-pr` to self-review the diff, confirm the checks, and write the pull request.

## When the guidance is wrong

The skills and `AGENTS.md` files are living guidance.
If a step is outdated or gets in the way for a good reason, say why and propose the change in your pull request.
