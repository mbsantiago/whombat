# Pin workflow recording sources to dataset bindings

Annotation projects, evaluation sets, and model runs each pin one Dataset Binding per Recording while they use it.
Clips and sound events retain their shared Recording identity, while the chosen binding records which dataset supplied the audio.
Playback and export use that binding so that resolving an available copy cannot change workflow provenance.

## Source lifecycle

Adding material establishes a source or reuses the workflow’s existing choice.
Copying material between workflows carries its source forward; a conflict requires an explicit choice consistent with any source the destination already uses.
The source stays fixed while the workflow uses the recording, and file moves within the same dataset update the binding’s locator.
Deleting an in-use binding is blocked.
Removing the last use of a recording or deleting the workflow releases its source reference and preserves the underlying data.

## Source resolution

Import can select and persist a binding once the recording’s identity is established.
An explicit assignment can fill a missing source for existing work.
Playback and export report missing sources; playback reports an offline source as unavailable.
