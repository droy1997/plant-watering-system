from datetime import datetime, time
from zoneinfo import ZoneInfo

from plants.model import Run
from plants.schedule import last_slot, last_slot_ran, next_slot

TZ = ZoneInfo("America/Los_Angeles")
EIGHT = time(8, 0)


def test_last_slot_same_day_after_time():
    now = datetime(2026, 12, 13, 9, 0, tzinfo=TZ)  # Sunday
    assert last_slot("Sunday", EIGHT, now) == datetime(2026, 12, 13, 8, 0, tzinfo=TZ)


def test_last_slot_same_day_before_time_goes_back_a_week():
    now = datetime(2026, 12, 13, 7, 59, tzinfo=TZ)
    assert last_slot("Sunday", EIGHT, now) == datetime(2026, 12, 6, 8, 0, tzinfo=TZ)


def test_next_slot_midweek():
    now = datetime(2026, 12, 9, 12, 0, tzinfo=TZ)  # Wednesday
    assert next_slot("Sunday", EIGHT, now) == datetime(2026, 12, 13, 8, 0, tzinfo=TZ)
    assert next_slot("Thursday", time(6, 30), now) == datetime(2026, 12, 10, 6, 30, tzinfo=TZ)


def test_last_slot_ran_from_history():
    slot = datetime(2026, 12, 13, 8, 0, tzinfo=TZ)
    run = Run(kind="sequence", source="scheduled", started_at=slot)
    assert last_slot_ran(slot, [run], [])
    manual = Run(kind="sequence", source="manual", started_at=slot)
    assert not last_slot_ran(slot, [manual], ["never"])


def test_last_slot_ran_from_device_times():
    slot = datetime(2026, 12, 13, 8, 0, tzinfo=TZ)
    assert last_slot_ran(slot, [], ["never", "2026-12-13 08:01"])
    assert not last_slot_ran(slot, [], ["2026-12-06 08:01"])
