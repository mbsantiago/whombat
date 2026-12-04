# Whombat

Whombat organizes recordings and supports the annotation and evaluation of sound events.

## Language

**Audio Buffer**:
Decoded audio samples paired with the sample rate that gives their frame sequence its timing.

**Clip**:
A fragment of a recording with a definite start and end time.
_Avoid_: Segment, interval

**Dataset Import**:
Creation of a new Whombat dataset from an external dataset document, with bindings for verified recordings.

**Dataset Extension**:
Addition of material from an external dataset document to an explicitly selected existing dataset.

**Preprocessing Step**:
One configured transformation that takes an Audio Buffer and produces an Audio Buffer.

**Preprocessing Pipeline**:
An ordered sequence of Preprocessing Steps applied to decoded audio for a download or spectrogram.

**Spectrogram**:
A time–frequency grid of values representing the audio in a recording or clip, with coordinates for both axes.

**Spectrogram Image**:
A visual rendering of a Spectrogram that maps its values to colors.
