from datetime import datetime, timedelta

from plants.model import Plant
from plants.tracker import RunTracker, skipped_plants

T0 = datetime(2026, 12, 13, 8, 0, 0)


def at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def make():
    runs = []
    return RunTracker(runs.append), runs


def test_sequence_collects_pumps_in_order():
    t, runs = make()
    t.sequence(True, at(0), "scheduled")
    t.pump(1, "Basil", True, at(0.1))
    t.pump(1, "Basil", False, at(3.1))
    t.pump(3, "Fern", True, at(3.2))
    t.pump(3, "Fern", False, at(7.7))
    assert runs == []
    t.sequence(False, at(8), "scheduled")
    [run] = runs
    assert (run.kind, run.source) == ("sequence", "scheduled")
    assert [(w.plant, w.name, w.seconds) for w in run.waterings] == [
        (1, "Basil", 3.0),
        (3, "Fern", 4.5),
    ]
    assert run.ended_at == at(8)


def test_single_watering_outside_sequence():
    t, runs = make()
    t.pump(2, "Monstera", True, at(0))
    t.pump(2, "Monstera", False, at(10))
    [run] = runs
    assert (run.kind, run.source) == ("single", "manual")
    assert run.waterings[0].seconds == 10.0


def test_pump_off_without_on_is_ignored():
    t, runs = make()
    t.pump(2, "Monstera", False, at(1))
    assert runs == []


def test_open_pump_is_counted_when_sequence_ends():
    t, runs = make()
    t.sequence(True, at(0), "manual")
    t.pump(1, "Basil", True, at(1))
    t.sequence(False, at(4), "manual")
    [run] = runs
    assert run.waterings[0].seconds == 3.0


def test_skip_reasons():
    plants = [
        Plant(1, "A", pot=True, enabled=True, seconds=3),
        Plant(2, "B", pot=True, enabled=False, seconds=3),
        Plant(3, "C", pot=False, enabled=True, seconds=3),
        Plant(4, "D", pot=True, enabled=True, seconds=0),
        Plant(5, "E", pot=True, enabled=True, seconds=3),
    ]
    skipped = skipped_plants(plants, watered={1})
    assert [(s.plant, s.reason) for s in skipped] == [
        (2, "turned off"),
        (3, "no pot"),
        (4, "0 s"),
        (5, "not run (stopped)"),
    ]
