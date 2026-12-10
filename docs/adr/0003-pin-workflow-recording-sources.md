# Pin workflow recording sources to dataset bindings

## Status

Accepted

## Date

2026-11-30

## Context

A Recording can be bound in several datasets, and different datasets may hold identical bytes.
Resolving whichever copy is available at read time means a workflow can silently change which dataset supplied its audio.

## Decision

Annotation projects, evaluation sets, and model runs each pin one Dataset Binding per Recording while they use it.
Clips and sound events retain their shared Recording identity, while the chosen binding records which dataset supplied the audio.
Playback and export use that binding so that resolving an available copy cannot change workflow provenance.

### Source lifecycle

Adding material establishes a source or reuses the workflow’s existing choice.
Copying material between workflows carries its source forward; a conflict requires an explicit choice consistent with any source the destination already uses.
The source stays fixed while the workflow uses the recording, and file moves within the same dataset update the binding’s locator.
Deleting an in-use binding is blocked.
Removing the last use of a recording or deleting the workflow releases its source reference and preserves the underlying data.

### Source resolution

Import can select and persist a binding once the recording’s identity is established.
An explicit assignment can fill a missing source for existing work.
Playback and export report missing sources; playback reports an offline source as unavailable.

### Annotation projects first

Annotation projects are implemented first.
Evaluation sets and model runs follow once the annotation-project lifecycle is validated.

- When a task is added and the caller names no dataset, the source is the lowest dataset ID that binds the recording.
  A named dataset must bind the recording and must agree with any existing source.
- Existing projects are backfilled by the same rule.
  The migration logs inferred choices and recordings without bindings, and keeps every task.
- Export always uses the pinned binding; it takes no dataset argument.
- AOEF import prefers the binding whose locator matches the incoming path, omits recordings that have no binding, and fails only when none of the project's recordings can be bound.

## Consequences

- A dataset or binding that an annotation project still uses cannot be deleted; the error names the projects.
- Recordings without a binding keep their tasks, but export reports them until a source is assigned.
- Dataset identifiers in AOEF and a user interface to repair sources are left to later work.
