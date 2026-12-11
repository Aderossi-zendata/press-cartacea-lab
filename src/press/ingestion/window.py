"""Which days to read from DataStampa.

AS-IS (SchedulerService.execute + DateService.datesFromTo:51-77):
  a `from` bookmark in the DB; once a full day has passed, the service reads the day just completed
  plus the 30 previous days (31 XMLs) and moves the bookmark forward. In practice: once a day,
  D-1 with a 30-day re-check, to catch articles removed ("x") or added late.

TO-BE: no bookmark. Every run reads a window of days ending yesterday (or today).
Re-reading is harmless because bronze only stores rows that changed (see bronze.py).
  - frequent run (e.g. every 30 min): recheck_days=1, include_today=True
  - daily re-check run: recheck_days=30 (same behaviour as the AS-IS)
  - catch-up after an outage: explicit start/end dates
"""
from __future__ import annotations

from datetime import date, timedelta


def days_to_read(today: date, recheck_days: int = 30, include_today: bool = False) -> list[date]:
    """Yesterday + the `recheck_days` days before it (+ today if requested), oldest first."""
    if recheck_days < 0:
        raise ValueError("recheck_days must be >= 0")
    last = today if include_today else today - timedelta(days=1)
    first = today - timedelta(days=1 + recheck_days)
    return date_range(first, last)


def date_range(start: date, end: date) -> list[date]:
    if end < start:
        raise ValueError(f"empty range: {start} -> {end}")
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
