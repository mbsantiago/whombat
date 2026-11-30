# Workflow recording sources: rollout plan

[ADR 0003](../../adr/0003-pin-workflow-recording-sources.md) defines how workflows retain a chosen dataset binding. The storage cutover and the provenance rollout can ship independently.

## Finish the storage cutover

1. Move the remaining path-dependent callers to dataset bindings. Finish annotation-project AOEF compatibility, cover evaluation-set and model-run interchange, and audit recording search and scan-after-create. For reads without a stored source, use an explicit dataset when supplied and the storage resolver otherwise. For AOEF export, use portable binding locators and report missing or ambiguous paths.
2. Remove the legacy `Recording.path` and `Dataset.audio_dir` columns after their callers are migrated. Amend the existing feature revision `2579e911fbdb` for this cutover and validate SQLite and PostgreSQL upgrade and downgrade.

## Add pinned sources in a follow-up

1. Start with annotation projects. Store one binding per recording in each project. Capture or reuse it when adding tasks, use it for playback and export, protect it from deletion while referenced, and release it when the last use is removed. Keep clips and recordings shared.
2. Backfill existing projects using the lowest dataset ID and log inferred choices and missing bindings in a separate migration report. Preserve existing material when a binding is missing. If `2579e911fbdb` is still unpublished and unapplied in supported deployments, amend it; once shipped, use a new revision so existing installations receive the backfill.
3. On AOEF import, verify recording identity, prefer the incoming locator, and persist the selected binding. Report per-recording omissions and import the usable subset; abort on an import-wide storage failure or when all referenced recordings fail. Keep the existing HTTP success response.
4. Extend the same lifecycle to evaluation sets and model runs after validating annotation projects end to end. Dataset identifiers in AOEF and a source-repair UI belong to later work.
