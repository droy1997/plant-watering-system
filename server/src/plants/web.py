import asyncio
import hashlib
import logging
from contextlib import asynccontextmanager
from datetime import datetime, time
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .auth import AccessVerifier
from .config import Settings
from .esp import EspLink, EspUnavailable
from .history import History
from .model import Run
from .notify import Discord, format_run
from .schedule import DAYS, last_slot, last_slot_ran, next_slot
from .tracker import RunTracker, skipped_plants

log = logging.getLogger(__name__)
HERE = Path(__file__).parent
NAME_MAX_LENGTH = 24


class Service:
    def __init__(self, settings: Settings, esp: EspLink | None = None):
        self.settings = settings
        self.history = History(settings.db_path)
        self.discord = (
            Discord(settings.discord_bot_token, settings.discord_channel_id)
            if settings.discord_enabled
            else None
        )
        self.names = self.history.names()
        self.tracker = RunTracker(self._run_finished)
        self.esp = esp or EspLink(
            settings, self.tracker.pump, self.tracker.sequence, plant_names=self.names
        )
        self._tasks: set[asyncio.Task] = set()

    def _run_finished(self, run: Run) -> None:
        if run.kind == "sequence":
            watered = {w.plant for w in run.waterings}
            run.skipped = skipped_plants(self.esp.snapshot().plants, watered)
        self.history.add(run)
        log.info("Run finished: %s %s, %d watered", run.kind, run.source, len(run.waterings))
        if self.discord:
            task = asyncio.get_running_loop().create_task(
                self.discord.post(format_run(run, self.settings.tz))
            )
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)


def short_date(value: str) -> str:
    """'2026-12-06 08:00' from the ESP -> 'Dec 6'."""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M").strftime("%b %-d")
    except ValueError:
        return value


def create_app(settings: Settings | None = None, service: Service | None = None) -> FastAPI:
    settings = settings or Settings()
    svc = service or Service(settings)
    verify = AccessVerifier(settings)
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.filters["short_date"] = short_date
    # Changes with every deploy that touches the CSS or JS, so browsers and
    # Cloudflare fetch the new files instead of serving cached ones.
    asset_version = hashlib.sha256(
        b"".join((HERE / "static" / f).read_bytes() for f in ("style.css", "app.js"))
    ).hexdigest()[:10]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await svc.esp.start()
        yield
        await svc.esp.stop()
        svc.history.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    User = Annotated[str, Depends(verify)]

    def write_access(request: Request, email: User) -> str:
        # Blocks cross-site form posts: other sites cannot set custom headers.
        if request.headers.get("x-plants") != "1":
            raise HTTPException(403, "Missing request header")
        return email

    Writer = Annotated[str, Depends(write_access)]

    def context(request: Request) -> dict:
        snap = svc.esp.snapshot()
        now = datetime.now(settings.tz)
        runs = svc.history.recent(settings.history_limit)
        schedule = None
        if snap.schedule_day and snap.schedule_time:
            slot = last_slot(snap.schedule_day, snap.schedule_time, now)
            schedule = {
                "next": next_slot(snap.schedule_day, snap.schedule_time, now),
                "last": slot,
                "last_ran": last_slot_ran(slot, runs),
            }
        return {
            "request": request,
            "snap": snap,
            "runs": runs,
            "schedule": schedule,
            "days": DAYS,
            "tz": settings.tz,
            "asset_version": asset_version,
            "name_max_length": NAME_MAX_LENGTH,
        }

    @app.get("/healthz")
    async def healthz():
        return {"ok": True, "esp_online": svc.esp.online}

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request, _: User):
        return templates.TemplateResponse(request, "index.html", context(request))

    @app.get("/status", response_class=HTMLResponse)
    async def status(request: Request, _: User):
        return templates.TemplateResponse(request, "status.html", context(request))

    def ok(message: str) -> JSONResponse:
        return JSONResponse({"ok": True, "message": message})

    def plant_or_404(n: int):
        plant = svc.esp.snapshot().plant(n)
        if plant is None:
            raise HTTPException(404, f"No plant {n}")
        return plant

    @app.exception_handler(EspUnavailable)
    async def esp_unavailable(request: Request, exc: EspUnavailable):
        return JSONResponse({"ok": False, "message": str(exc)}, status_code=503)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse({"ok": False, "message": exc.detail}, status_code=exc.status_code)

    @app.post("/plants/{n}/enabled")
    async def set_enabled(n: int, email: Writer, on: Annotated[bool, Form()] = False):
        plant = plant_or_404(n)
        svc.esp.set_enabled(n, on)
        log.info("%s turned %s %s", email, plant.name, "on" if on else "off")
        return ok(f"{plant.name} {'included in' if on else 'left out of'} the schedule")

    @app.post("/plants/{n}/name")
    async def set_name(n: int, email: Writer, name: Annotated[str, Form()]):
        plant = plant_or_404(n)
        name = " ".join(name.split())
        if not 1 <= len(name) <= NAME_MAX_LENGTH:
            raise HTTPException(422, f"Name must be 1 to {NAME_MAX_LENGTH} characters")
        svc.history.set_name(n, name)
        svc.names[n] = name
        log.info("%s renamed %s to %s", email, plant.name, name)
        return ok(f"Renamed to {name}")

    @app.post("/plants/{n}/seconds")
    async def set_seconds(n: int, email: Writer, seconds: Annotated[float, Form()]):
        plant = plant_or_404(n)
        if not 0 <= seconds <= svc.esp.snapshot().max_seconds:
            raise HTTPException(422, "Duration out of range")
        svc.esp.set_seconds(n, seconds)
        log.info("%s set %s to %.1fs", email, plant.name, seconds)
        return ok(f"{plant.name}: {seconds:g}s per watering")

    @app.post("/plants/{n}/water")
    async def water(n: int, email: Writer, seconds: Annotated[float, Form()]):
        plant = plant_or_404(n)
        snap = svc.esp.snapshot()
        if not 0 < seconds <= snap.max_seconds:
            raise HTTPException(422, f"Duration must be between 0 and {snap.max_seconds:g}s")
        if snap.busy:
            raise HTTPException(409, "Another watering is running")
        if not plant.pot:
            raise HTTPException(409, f"No pot on {plant.name}")
        await svc.esp.water(n, seconds)
        log.info("%s watered %s for %.1fs", email, plant.name, seconds)
        return ok(f"Watering {plant.name} for {seconds:g}s")

    @app.post("/sequence/run")
    async def run_sequence(email: Writer):
        if svc.esp.snapshot().busy:
            raise HTTPException(409, "Another watering is running")
        svc.esp.run_sequence()
        log.info("%s started the sequence", email)
        return ok("Sequence started")

    @app.post("/stop")
    async def stop(email: Writer):
        svc.esp.stop_all()
        log.info("%s pressed stop", email)
        return ok("Stopped")

    @app.post("/schedule")
    async def set_schedule(email: Writer, day: Annotated[str, Form()], at: Annotated[str, Form()]):
        if day not in DAYS:
            raise HTTPException(422, "Unknown day")
        try:
            when = time.fromisoformat(at)
        except ValueError:
            raise HTTPException(422, "Time must be HH:MM") from None
        svc.esp.set_schedule(day, when)
        log.info("%s set the schedule to %s %s", email, day, when.strftime("%H:%M"))
        return ok(f"Schedule: every {day} at {when.strftime('%H:%M')}")

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    uvicorn.run(create_app(), host="0.0.0.0", port=8080, proxy_headers=False)  # noqa: S104
