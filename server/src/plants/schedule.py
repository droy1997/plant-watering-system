"""Weekly schedule arithmetic: next run and whether the last one happened."""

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


def last_slot_ran(slot: datetime, runs: list[Run], last_watered: list[str]) -> bool:
    """True if a scheduled run is recorded for `slot`, or the device says it watered since.

    `last_watered` are the device's "YYYY-MM-DD HH:MM" strings in local time.
    """
    for run in runs:
        if run.source == "scheduled" and run.started_at >= slot - timedelta(minutes=1):
            return True
    stamp = slot.strftime("%Y-%m-%d %H:%M")
    return any(lw != "never" and lw >= stamp for lw in last_watered if lw)
