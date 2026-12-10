"""Watering history (one SQLite row per finished run) and plant names."""

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .model import Run, Skip, Watering

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL,
    source      TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    ended_at    TEXT,
    waterings   TEXT NOT NULL,
    skipped     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_started ON runs (started_at);
CREATE TABLE IF NOT EXISTS plant_names (
    plant  INTEGER PRIMARY KEY,
    name   TEXT NOT NULL
);
"""


class History:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(SCHEMA)

    def add(self, run: Run) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO runs (kind, source, started_at, ended_at, waterings, skipped)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    run.kind,
                    run.source,
                    run.started_at.isoformat(),
                    run.ended_at.isoformat() if run.ended_at else None,
                    json.dumps([asdict(w) for w in run.waterings]),
                    json.dumps([asdict(s) for s in run.skipped]),
                ),
            )

    def recent(self, limit: int) -> list[Run]:
        rows = self._db.execute(
            "SELECT kind, source, started_at, ended_at, waterings, skipped"
            " FROM runs ORDER BY started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            Run(
                kind=kind,
                source=source,
                started_at=datetime.fromisoformat(started),
                ended_at=datetime.fromisoformat(ended) if ended else None,
                waterings=[Watering(**w) for w in json.loads(waterings)],
                skipped=[Skip(**s) for s in json.loads(skipped)],
            )
            for kind, source, started, ended, waterings, skipped in rows
        ]

    def names(self) -> dict[int, str]:
        return dict(self._db.execute("SELECT plant, name FROM plant_names").fetchall())

    def set_name(self, plant: int, name: str) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO plant_names (plant, name) VALUES (?, ?)"
                " ON CONFLICT (plant) DO UPDATE SET name = excluded.name",
                (plant, name),
            )

    def close(self) -> None:
        self._db.close()
