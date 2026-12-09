# Domain Docs

Whombat keeps its domain language and architecture decisions in the repository.
Read them before exploring or changing an area, so names, tests, and proposals match how the project already talks about itself.

## Read these first

- **`GLOSSARY.md`** at the repo root defines the domain terms.
- **`docs/adr/`** records architecture decisions.
  Read the ones that touch the area you are about to work in.

This is a single-context repository: one glossary and one set of ADRs cover the whole project.

## Use the glossary's vocabulary

When your output names a domain concept (an issue title, a refactor proposal, a hypothesis, a test name), use the term as `GLOSSARY.md` defines it.
Don't drift to synonyms the glossary says to avoid.

If the concept you need isn't in the glossary, either you are inventing language the project doesn't use (reconsider) or there is a real gap.
Note the gap in your issue or pull request so a maintainer can add the term.

## Flag ADR conflicts

If your change contradicts an existing ADR, say so explicitly rather than silently overriding it:

> Contradicts ADR 0002 (separate REST handling from the Python API), but worth reopening because…

## Adding to the glossary and ADRs

Add a term to `GLOSSARY.md` when a change introduces a real domain concept.
Record a decision as a new ADR in `docs/adr/` with the next unused number; see the `whombat-docs` skill for the format.
