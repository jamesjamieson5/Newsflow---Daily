"""London-aware time window. The digest covers the trailing `window_hours`
ending at run time; `cutoff_hour` is used for labelling and CI scheduling."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def window(settings, ref: datetime | None = None) -> tuple[datetime, datetime]:
    """Return (start_utc, end_utc) for the digest window."""
    end = (ref or now_utc()).astimezone(timezone.utc)
    start = end - timedelta(hours=settings.window_hours)
    return start, end


def to_london(dt: datetime, tz: str = "Europe/London") -> datetime:
    return dt.astimezone(ZoneInfo(tz))


def london_label(dt: datetime, tz: str = "Europe/London") -> str:
    return to_london(dt, tz).strftime("%H:%M %Z")
