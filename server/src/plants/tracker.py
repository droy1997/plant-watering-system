"""Turns pump and sequence state changes from the device into finished runs.

The device reports "Plant N watering" on/off and "Sequence running" on/off.
A sequence run collects every pump that ran between sequence on and off.
A pump that runs outside a sequence is a single manual watering.
"""

from collections.abc import Callable
from datetime import datetime

from .model import Plant, Run, Skip, Watering


class RunTracker:
    def __init__(self, on_finished: Callable[[Run], None]):
        self._on_finished = on_finished
        self._run: Run | None = None
        self._pump_started: dict[int, datetime] = {}

    @property
    def current(self) -> Run | None:
        return self._run

    def sequence(self, running: bool, now: datetime, source: str) -> None:
        if running:
            self._finish(now)  # a single watering cannot overlap a sequence; close it
            self._run = Run(kind="sequence", source=source or "manual", started_at=now)
        elif self._run is not None and self._run.kind == "sequence":
            self._finish(now)

    def pump(self, plant: int, name: str, on: bool, now: datetime) -> None:
        if on:
            self._pump_started[plant] = now
            if self._run is None:
                self._run = Run(kind="single", source="manual", started_at=now)
            return
        started = self._pump_started.pop(plant, None)
        if started is None or self._run is None:
            return
        seconds = round((now - started).total_seconds(), 1)
        self._run.waterings.append(Watering(plant=plant, name=name, seconds=seconds))
        if self._run.kind == "single":
            self._finish(now)

    def _finish(self, now: datetime) -> None:
        run, self._run = self._run, None
        if run is None:
            return
        # Pumps still marked on (e.g. connection lost) are counted up to now.
        for plant, started in self._pump_started.items():
            seconds = round((now - started).total_seconds(), 1)
            run.waterings.append(Watering(plant=plant, name=f"Plant {plant}", seconds=seconds))
        self._pump_started.clear()
        run.ended_at = now
        self._on_finished(run)


def skipped_plants(plants: list[Plant], watered: set[int]) -> list[Skip]:
    """Why each plant that was not watered in a sequence was left out."""
    out = []
    for p in plants:
        if p.n in watered:
            continue
        if not p.enabled:
            reason = "turned off"
        elif not p.pot:
            reason = "no pot"
        elif p.seconds <= 0:
            reason = "0 s"
        else:
            reason = "not run (stopped)"
        out.append(Skip(plant=p.n, name=p.name, reason=reason))
    return out
