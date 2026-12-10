# Whombat

Whombat organizes recordings and supports the annotation and evaluation of sound events.

## Language

**Audio Buffer**:
Decoded audio samples paired with the sample rate that gives their frame sequence its timing.

**Clip**:
A fragment of a recording with a definite start and end time.
_Avoid_: Segment, interval

**Dataset Binding**:
The association between a Recording and the location of its audio in a particular dataset.

**Dataset Extension**:
Addition of material from an external dataset document to an explicitly selected existing dataset.

**Dataset Import**:
Creation of a new Whombat dataset from an external dataset document, with bindings for verified recordings.

**Preprocessing Step**:
One configured transformation that takes an Audio Buffer and produces an Audio Buffer.

**Preprocessing Pipeline**:
An ordered sequence of Preprocessing Steps applied to decoded audio for a download or spectrogram.

**Recording**:
A shared identity for a piece of recorded audio and its metadata, independent of where copies are stored.

**Recording Source**:
The single Dataset Binding chosen for a Recording within an annotation project, evaluation set, or model run. Its current location is the workflow’s reference for playback and export.

**Spectrogram**:
A time–frequency grid of values representing the audio in a recording or clip, with coordinates for both axes.

**Spectrogram Image**:
A visual rendering of a Spectrogram that maps its values to colors.
