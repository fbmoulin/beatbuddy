class BeatBuddyError(Exception):
    """Base error for the BeatBuddy pipeline."""


class StageExecutionError(BeatBuddyError):
    """Raised when a stage cannot complete."""


class JobNotFoundError(BeatBuddyError):
    """Raised when a persisted job cannot be found."""


class CommandTimeoutError(StageExecutionError):
    """Raised when an external command exceeds its time limit."""


class BeatBuddyInternalError(BeatBuddyError):
    """Raised when an unexpected internal error occurs in the pipeline logic."""
