---
name: whombat-docs
description: Use when writing or revising Whombat documentation, including MkDocs pages under back/docs, the user guide, developer guide, reference pages, ADRs, and Python docstrings.
---

# Whombat documentation

## Principles

- Write for people.
  Open each page or major section with a few sentences that explain why the topic matters and what the reader will understand or be able to do.
- Use plain, simple language.
  Choose higher-level explanations before implementation detail; use technical terms when they add precision, and explain them for readers who may not know them.
  Be precise without becoming pedantic or telegraphic.
  Keep prose concise while giving readers enough context to follow the idea.
- Match the level of detail to the section's purpose.
  Keep section introductions broad enough to orient readers to the whole section; use specific examples to make ideas concrete without defining the section too narrowly.
- Make each page self-contained.
  Introduce concepts and code names where they first matter: explain what they do, why they matter here, and who uses them when that affects the reader.
  Link to related pages for details.
- Link mentions of functions, classes, and methods to their reference entries using mkdocstrings cross-references, such as `` [`Object`][full.path.Object] ``.
  When a name appears several times close together, such as in one paragraph, link the first mention.
- Match the audience to the section:
  - The User Guide serves Whombat users, especially bioacousticians preparing data for annotation.
    Explain how to complete their work without exposing internal implementation details.
  - The Developer Guide serves computational ecologists who know some Python and want to use the Python API or contribute to Whombat.
    Assume they are new to the codebase and may have limited Python experience; explain the concepts and steps they need to get started.
  - The Reference serves developers consuming the code.
    Keep it precise and simple, and explain concepts instead of compressing them into terse descriptions.
- Python docstrings use NumPy style.

## Where things go

- `back/docs/user_guide/`: for bioacousticians.
  How to get work done; no internal names.
- `back/docs/developer_guide/`: for computational ecologists.
  `understanding/` explains concepts, `guides/` walks through tasks, `quickstart.md` gets people started.
- `back/docs/reference/`: precise mkdocstrings reference pages.
  New public API objects need an entry here.
- `docs/adr/`: one decision per file, with Status, Date, Context, Decision, and Consequences.
  Use the next unused number in `docs/adr/` and never reuse one.
- Every new page must be added to `nav` in `back/mkdocs.yml` (user guide pages may also need `back/mkdocs-guide.yml`).
- Use the glossary terms from `GLOSSARY.md`; add a term there when the change introduces a real domain concept.

## Verify

- `cd back && just build-docs` must succeed without new warnings about unresolved cross-references.
- If you changed user-guide pages, `cd back && just build-guide` rebuilds the copy bundled with the app into `src/whombat/user_guide`, which is not tracked, so do not commit its output.
- Fix stale statements you notice nearby (for example, type checking is done with `ty`, not Pyright).
