class BeatBuddyError(Exception):
    """Base error for the BeatBuddy pipeline."""


class StageExecutionError(BeatBuddyError):
    """Raised when a stage cannot complete."""


class JobNotFoundError(BeatBuddyError):
    """Raised when a persisted job cannot be found."""
