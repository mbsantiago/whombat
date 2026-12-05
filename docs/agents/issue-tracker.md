# Issue tracker: GitHub

Issues and tasks for this repo live in GitHub Issues. Use the `gh` CLI for issue operations.

## Conventions

- **Find ready work**: `gh issue list --state open` with the relevant label filters.
- **Search tasks**: `gh issue list --search "query"` or `gh search issues "query"`.
- **Inspect a task**: `gh issue view <number>` for its description, status, labels, and comments.
- **Create a task**: `gh issue create --title "..." --body "..."`.
- **Update status or details**: use `gh issue edit <number>` to change labels, assignees, title, or body; use `gh issue close <number>` to close an issue.
- **Leave durable handoff context**: `gh issue comment <number> --body "..."`.
- Use GitHub's issue dependencies and sub-issues when available to represent blockers and parent-child relationships.

Infer the repository from its Git remote. Before creating issues, confirm that `gh` is targeting this repository with `gh repo view`.
