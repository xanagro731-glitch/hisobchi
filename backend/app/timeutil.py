from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from .config import get_settings


def tz() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def now_local() -> datetime:
    """Current wall-clock time in the app timezone, naive, second precision."""
    return datetime.now(tz()).replace(tzinfo=None, microsecond=0)


def to_local_naive(dt: datetime | None) -> datetime:
    if dt is None:
        return now_local()
    if dt.tzinfo is not None:
        dt = dt.astimezone(tz()).replace(tzinfo=None)
    return dt.replace(microsecond=0)
