import asyncio

from aioesphomeapi import BinarySensorInfo, BinarySensorState, TextSensorInfo, TextSensorState

from plants.config import Settings
from plants.esp import EspLink

ENTITIES = {
    1: BinarySensorInfo(key=1, name="Sequence running"),
    2: BinarySensorInfo(key=2, name="Plant 1 watering"),
    3: TextSensorInfo(key=3, name="Plant 1 name"),
    4: TextSensorInfo(key=4, name="Run source"),
}


def make_link():
    events = []
    settings = Settings(esp_host="esp.test", esp_api_key="x", auth_disabled=True, _env_file=None)

    async def build():
        return EspLink(
            settings,
            on_pump=lambda n, name, on, now: events.append(("pump", n, name, on)),
            on_sequence=lambda running, now, source: events.append(("seq", running, source)),
        )

    link = asyncio.run(build())
    link._names = {k: e.name for k, e in ENTITIES.items()}
    return link, events


def test_first_states_are_a_baseline():
    link, events = make_link()
    link._state_changed(BinarySensorState(key=1, state=True))
    link._state_changed(BinarySensorState(key=2, state=True))
    assert events == []


def test_changes_after_baseline_are_reported():
    link, events = make_link()
    link._state_changed(TextSensorState(key=3, state="Basil"))
    link._state_changed(BinarySensorState(key=1, missing_state=True))
    link._state_changed(BinarySensorState(key=2, state=False))
    link._state_changed(TextSensorState(key=4, state="scheduled"))
    link._state_changed(BinarySensorState(key=1, state=True))
    link._state_changed(BinarySensorState(key=2, state=True))
    link._state_changed(BinarySensorState(key=2, state=True))
    link._state_changed(BinarySensorState(key=2, state=False))
    link._state_changed(BinarySensorState(key=1, state=False))
    assert events == [
        ("seq", True, "scheduled"),
        ("pump", 1, "Basil", True),
        ("pump", 1, "Basil", False),
        ("seq", False, "scheduled"),
    ]
