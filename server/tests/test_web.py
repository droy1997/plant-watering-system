from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from plants.config import Settings
from plants.model import Plant, Snapshot
from plants.web import Service, create_app

HEADERS = {"X-Plants": "1"}
TZ = ZoneInfo("America/Los_Angeles")


class FakeEsp:
    def __init__(self):
        self.online = True
        self.calls = []
        self.snap = Snapshot(
            online=True,
            plants=[
                Plant(1, "Basil", pot=True, enabled=True, seconds=3, last_watered="never"),
                Plant(2, "Fern", pot=False, enabled=True, seconds=4),
            ],
            schedule_day="Sunday",
            schedule_time=time(8, 0),
        )

    async def start(self):
        pass

    async def stop(self):
        pass

    def snapshot(self):
        return self.snap

    def set_enabled(self, n, on):
        self.calls.append(("enabled", n, on))

    def set_seconds(self, n, seconds):
        self.calls.append(("seconds", n, seconds))

    def set_schedule(self, day, at):
        self.calls.append(("schedule", day, at))

    def run_sequence(self):
        self.calls.append(("sequence",))

    def stop_all(self):
        self.calls.append(("stop",))

    async def water(self, n, seconds):
        self.calls.append(("water", n, seconds))


@pytest.fixture
def env(tmp_path):
    settings = Settings(
        esp_host="esp.test",
        esp_api_key="x",
        auth_disabled=True,
        db_path=tmp_path / "plants.db",
        _env_file=None,
    )
    esp = FakeEsp()
    service = Service(settings, esp=esp)
    with TestClient(create_app(settings, service)) as client:
        yield client, esp, service


def test_page_renders(env):
    client, _, _ = env
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Basil" in resp.text and "Fern" in resp.text
    assert "Content-Security-Policy" in resp.headers


def test_post_requires_header(env):
    client, esp, _ = env
    assert client.post("/sequence/run").status_code == 403
    assert esp.calls == []


def test_toggle_and_duration(env):
    client, esp, _ = env
    assert (
        client.post("/plants/1/enabled", data={"on": "false"}, headers=HEADERS).status_code == 200
    )
    assert (
        client.post("/plants/1/seconds", data={"seconds": "5.5"}, headers=HEADERS).status_code
        == 200
    )
    assert esp.calls == [("enabled", 1, False), ("seconds", 1, 5.5)]


def test_water_rules(env):
    client, esp, _ = env
    assert client.post("/plants/2/water", data={"seconds": "3"}, headers=HEADERS).status_code == 409
    assert (
        client.post("/plants/1/water", data={"seconds": "999"}, headers=HEADERS).status_code == 422
    )
    assert client.post("/plants/9/water", data={"seconds": "3"}, headers=HEADERS).status_code == 404
    esp.snap.sequence_running = True
    assert client.post("/plants/1/water", data={"seconds": "3"}, headers=HEADERS).status_code == 409
    esp.snap.sequence_running = False
    assert client.post("/plants/1/water", data={"seconds": "3"}, headers=HEADERS).status_code == 200
    assert esp.calls == [("water", 1, 3.0)]


def test_schedule(env):
    client, esp, _ = env
    assert (
        client.post("/schedule", data={"day": "Funday", "at": "08:00"}, headers=HEADERS).status_code
        == 422
    )
    assert (
        client.post("/schedule", data={"day": "Monday", "at": "07:30"}, headers=HEADERS).status_code
        == 200
    )
    assert esp.calls == [("schedule", "Monday", time(7, 30))]


def test_finished_run_is_saved_with_skips(env):
    client, _, service = env
    t = service.tracker
    t.sequence(True, datetime(2026, 12, 13, 8, 0, tzinfo=TZ), "scheduled")
    t.pump(1, "Basil", True, datetime(2026, 12, 13, 8, 0, 1, tzinfo=TZ))
    t.pump(1, "Basil", False, datetime(2026, 12, 13, 8, 0, 4, tzinfo=TZ))
    t.sequence(False, datetime(2026, 12, 13, 8, 0, 5, tzinfo=TZ), "scheduled")
    [run] = service.history.recent(5)
    assert [w.name for w in run.waterings] == ["Basil"]
    assert [(s.name, s.reason) for s in run.skipped] == [("Fern", "no pot")]
    assert "Skipped: Fern (no pot)" in client.get("/").text


def test_auth_required_when_enabled(tmp_path):
    settings = Settings(
        esp_host="esp.test",
        esp_api_key="x",
        cf_access_team_domain="team.cloudflareaccess.com",
        cf_access_aud="aud",
        db_path=tmp_path / "plants.db",
        _env_file=None,
    )
    service = Service(settings, esp=FakeEsp())
    with TestClient(create_app(settings, service)) as client:
        assert client.get("/").status_code == 403
        assert client.get("/", headers={"Cf-Access-Jwt-Assertion": "garbage"}).status_code == 403
        assert client.get("/healthz").status_code == 200


def test_settings_refuse_missing_auth():
    with pytest.raises(ValueError):
        Settings(esp_host="h", esp_api_key="k", _env_file=None)


def test_rename(env):
    client, esp, service = env
    resp = client.post("/plants/1/name", data={"name": "  Sweet   basil "}, headers=HEADERS)
    assert resp.status_code == 200
    assert client.post("/plants/1/name", data={"name": "   "}, headers=HEADERS).status_code == 422
    assert (
        client.post("/plants/1/name", data={"name": "x" * 25}, headers=HEADERS).status_code == 422
    )
    assert service.names == {1: "Sweet basil"}
    assert service.history.names() == {1: "Sweet basil"}
    assert esp.calls == []
