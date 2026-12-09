from datetime import datetime
from zoneinfo import ZoneInfo

from plants.model import Run, Skip, Watering
from plants.notify import format_run

TZ = ZoneInfo("America/Los_Angeles")
START = datetime(2026, 12, 13, 8, 0, tzinfo=TZ)


def test_sequence_message():
    run = Run(
        kind="sequence",
        source="scheduled",
        started_at=START,
        waterings=[Watering(1, "Monstera", 6.0), Watering(2, "Basil", 3.0)],
        skipped=[Skip(3, "Pothos", "no pot")],
    )
    text = format_run(run, TZ)
    assert text.startswith("**Plants watered - Sun Dec 13, 08:00 (scheduled)**")
    assert "Monstera    6.0s" in text
    assert "Basil       3.0s" in text
    assert "Skipped: Pothos (no pot)" in text


def test_single_message():
    run = Run(
        kind="single", source="manual", started_at=START, waterings=[Watering(2, "Basil", 4.5)]
    )
    assert format_run(run, TZ) == "Plant watered - Sun Dec 13, 08:00 (manual): Basil 4.5s"


def test_empty_sequence():
    run = Run(kind="sequence", source="manual", started_at=START)
    assert "No plants were watered." in format_run(run, TZ)
