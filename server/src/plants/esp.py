"""Connection to the ESP32 over the ESPHome native API.

Entities are looked up by their firmware names ("Plant 3 pot", "Schedule day"),
so plants can be added in the firmware alone. Names set on the web page
are stored by the server and win over the firmware names.
"""

import logging
import re
from collections.abc import Callable
from datetime import datetime, time
from typing import Any

from aioesphomeapi import (
    APIClient,
    EntityInfo,
    NumberInfo,
    ReconnectLogic,
    TimeState,
    UserService,
)

from .config import Settings
from .model import Plant, Snapshot

log = logging.getLogger(__name__)

PLANT_ENTITY = re.compile(r"^Plant (\d+) (.+)$")
_UNSEEN = object()


class EspUnavailable(Exception):
    pass


def _value(state: Any) -> Any:
    if getattr(state, "missing_state", False):
        return None
    if isinstance(state, TimeState):
        return time(state.hour, state.minute)
    return getattr(state, "state", None)


class EspLink:
    def __init__(
        self,
        settings: Settings,
        on_pump: Callable[[int, str, bool, datetime], None],
        on_sequence: Callable[[bool, datetime, str], None],
        plant_names: dict[int, str] | None = None,
    ):
        self._settings = settings
        self._tz = settings.tz
        self._on_pump = on_pump
        self._on_sequence = on_sequence
        self._plant_names = plant_names if plant_names is not None else {}
        self._client: APIClient | None = None
        self._reconnect: ReconnectLogic | None = None
        self.online = False
        self._entities: dict[str, EntityInfo] = {}
        self._names: dict[int, str] = {}
        self._services: dict[str, UserService] = {}
        self._states: dict[str, Any] = {}

    async def start(self) -> None:
        # The client needs a running event loop, so it is created here.
        s = self._settings
        self._client = APIClient(
            s.esp_host,
            s.esp_port,
            None,
            noise_psk=s.esp_api_key,
            client_info="plant-watering-system",
        )
        self._reconnect = ReconnectLogic(
            client=self._client,
            on_connect=self._connected,
            on_disconnect=self._disconnected,
            name=s.esp_host,
        )
        await self._reconnect.start()

    async def stop(self) -> None:
        if self._reconnect:
            await self._reconnect.stop()
            await self._client.disconnect()

    async def _connected(self) -> None:
        entities, services = await self._client.list_entities_services()
        self._entities = {e.name: e for e in entities}
        self._names = {e.key: e.name for e in entities}
        self._services = {s.name: s for s in services}
        self._client.subscribe_states(self._state_changed)
        self.online = True
        log.info("Connected to ESP (%d entities, %d actions)", len(entities), len(services))

    async def _disconnected(self, expected: bool) -> None:
        self.online = False
        log.warning("ESP disconnected")

    def _state_changed(self, state: Any) -> None:
        name = self._names.get(state.key)
        if name is None:
            return
        value = _value(state)
        previous = self._states.get(name, _UNSEEN)
        self._states[name] = value
        # The first state after the app starts is a baseline, not a change. A run
        # already in progress at that moment is not recorded.
        if previous is _UNSEEN or value == previous:
            return
        now = datetime.now(self._tz)
        if name == "Sequence running":
            self._on_sequence(bool(value), now, self._states.get("Run source") or "manual")
        elif (m := PLANT_ENTITY.match(name)) and m.group(2) == "watering":
            n = int(m.group(1))
            self._on_pump(n, self._plant_name(n), bool(value), now)

    def _plant_name(self, n: int) -> str:
        return self._plant_names.get(n) or self._states.get(f"Plant {n} name") or f"Plant {n}"

    def snapshot(self) -> Snapshot:
        numbers = sorted(
            {int(m.group(1)) for name in self._entities if (m := PLANT_ENTITY.match(name))}
        )
        s = self._states
        plants = [
            Plant(
                n=n,
                name=self._plant_name(n),
                pot=bool(s.get(f"Plant {n} pot")),
                enabled=bool(s.get(f"Plant {n} enabled")),
                seconds=float(s.get(f"Plant {n} seconds") or 0),
                watering=bool(s.get(f"Plant {n} watering")),
                last_watered=s.get(f"Plant {n} last watered") or "",
            )
            for n in numbers
        ]
        seconds_info = self._entities.get("Plant 1 seconds")
        return Snapshot(
            online=self.online,
            plants=plants,
            schedule_day=s.get("Schedule day"),
            schedule_time=s.get("Schedule time"),
            sequence_running=bool(s.get("Sequence running")),
            max_seconds=seconds_info.max_value if isinstance(seconds_info, NumberInfo) else 60,
        )

    def _entity(self, name: str) -> EntityInfo:
        if not self.online:
            raise EspUnavailable("The waterer is offline")
        try:
            return self._entities[name]
        except KeyError:
            raise EspUnavailable(f"The waterer has no entity '{name}'") from None

    def set_enabled(self, n: int, on: bool) -> None:
        self._client.switch_command(self._entity(f"Plant {n} enabled").key, on)

    def set_seconds(self, n: int, seconds: float) -> None:
        self._client.number_command(self._entity(f"Plant {n} seconds").key, seconds)

    def set_schedule(self, day: str, at: time) -> None:
        self._client.select_command(self._entity("Schedule day").key, day)
        self._client.time_command(self._entity("Schedule time").key, at.hour, at.minute, 0)

    def run_sequence(self) -> None:
        self._client.button_command(self._entity("Run sequence").key)

    def stop_all(self) -> None:
        self._client.button_command(self._entity("Stop all").key)

    async def water(self, n: int, seconds: float) -> None:
        if not self.online:
            raise EspUnavailable("The waterer is offline")
        service = self._services.get(f"water_plant_{n}")
        if service is None:
            raise EspUnavailable(f"The waterer has no action for plant {n}")
        await self._client.execute_service(service, {"seconds": float(seconds)})
