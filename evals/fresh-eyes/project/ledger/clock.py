"""The one source of the current time. Tests freeze it with set_now()."""

from datetime import datetime, timezone

_frozen = None


def now():
    return _frozen or datetime.now(timezone.utc)


def set_now(value):
    """Freeze the clock at value, or unfreeze it with None."""
    global _frozen
    _frozen = value
