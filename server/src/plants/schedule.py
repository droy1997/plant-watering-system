from datetime import datetime, time, timedelta

from .model import Run

# Same order as the "Schedule day" select in the firmware.
DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _weekday(day: str) -> int:
    """Python weekday (Monday=0) for a day name."""
    return (DAYS.index(day) - 1) % 7


def last_slot(day: str, at: time, now: datetime) -> datetime:
    """Most recent scheduled time at or before `now` (same tzinfo as `now`)."""
    days_back = (now.weekday() - _weekday(day)) % 7
    slot = datetime.combine((now - timedelta(days=days_back)).date(), at, tzinfo=now.tzinfo)
    if slot > now:
        slot -= timedelta(days=7)
    return slot


def next_slot(day: str, at: time, now: datetime) -> datetime:
    return last_slot(day, at, now) + timedelta(days=7)


def last_slot_ran(slot: datetime, runs: list[Run]) -> bool:
    return any(
        r.source == "scheduled" and r.started_at >= slot - timedelta(minutes=1) for r in runs
    )
