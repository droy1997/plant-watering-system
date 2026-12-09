"""What the app knows about the device and its plants at one moment."""

from dataclasses import dataclass, field
from datetime import datetime, time


@dataclass
class Plant:
    n: int
    name: str
    pot: bool = False
    enabled: bool = False
    seconds: float = 0.0
    watering: bool = False
    last_watered: str = ""  # as the device reports it: "YYYY-MM-DD HH:MM" or "never"


@dataclass
class Snapshot:
    online: bool
    plants: list[Plant]
    schedule_day: str | None = None
    schedule_time: time | None = None
    sequence_running: bool = False
    max_seconds: float = 60.0

    @property
    def busy(self) -> bool:
        return self.sequence_running or any(p.watering for p in self.plants)

    def plant(self, n: int) -> Plant | None:
        return next((p for p in self.plants if p.n == n), None)


@dataclass
class Watering:
    plant: int
    name: str
    seconds: float


@dataclass
class Skip:
    plant: int
    name: str
    reason: str


@dataclass
class Run:
    kind: str  # "sequence" (several plants in order) or "single" (one plant)
    source: str  # "scheduled" or "manual"
    started_at: datetime
    ended_at: datetime | None = None
    waterings: list[Watering] = field(default_factory=list)
    skipped: list[Skip] = field(default_factory=list)
