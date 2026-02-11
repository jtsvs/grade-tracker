# src/exceptions.py

class TrackerError(Exception):
    """Base exception for the Course Continuous Assessment Tracker."""
    pass

class ConfigError(TrackerError):
    """Raised when there's an issue with configuration."""
    pass

class DataValidationError(TrackerError):
    """Raised when data validation fails."""
    pass

class StudentNotFoundError(TrackerError):
    """Raised when a student is not found."""
    pass

class RecordNotFoundError(TrackerError):
    """Raised when a record event is not found."""
    pass

class InvalidActionError(TrackerError):
    """Raised for invalid record actions."""
    pass

class ConcurrencyError(TrackerError):
    """Raised for concurrency related issues, e.g., optimistic locking failed."""
    pass
