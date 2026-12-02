"""Exceptions raised by audio loading and processing."""

from whombat.exceptions import WhombatError

__all__ = ["InvalidAudioFileError", "PreprocessingStepError"]


class InvalidAudioFileError(RuntimeError, WhombatError):
    """Raised when an audio file is invalid or unreadable."""


class PreprocessingStepError(ValueError, WhombatError):
    """Identify a failed preprocessing step.

    Parameters
    ----------
    step_index : int
        Zero-based index of the step in the pipeline.
    kind : str
        Configured operation identifier.
    cause : Exception
        Failure reported by the operation.

    Attributes
    ----------
    step_index : int
        Zero-based index of the failed step.
    kind : str
        Configured operation identifier.
    """

    def __init__(self, step_index: int, kind: str, cause: Exception) -> None:
        self.step_index = step_index
        self.kind = kind
        super().__init__(f"Preprocessing step {step_index} ({kind}): {cause}")
