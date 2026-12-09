"""Discord message after each watering, posted by the existing bot."""

import logging

import httpx

from .model import Run

log = logging.getLogger(__name__)

API = "https://discord.com/api/v10"
MAX_LEN = 1900


def format_run(run: Run, tz) -> str:
    when = run.started_at.astimezone(tz).strftime("%a %b %-d, %H:%M")
    if run.kind == "single":
        w = run.waterings[0] if run.waterings else None
        if w is None:
            return f"Plant watering - {when} (manual): nothing ran"
        return f"Plant watered - {when} (manual): {w.name} {w.seconds:.1f}s"

    lines = [f"**Plants watered - {when} ({run.source})**"]
    if run.waterings:
        width = max(len(w.name) for w in run.waterings)
        body = "\n".join(f"{w.name:<{width}}  {w.seconds:5.1f}s" for w in run.waterings)
        lines.append(f"```\n{body}\n```")
    else:
        lines.append("No plants were watered.")
    if run.skipped:
        lines.append("Skipped: " + ", ".join(f"{s.name} ({s.reason})" for s in run.skipped))
    text = "\n".join(lines)
    return text if len(text) <= MAX_LEN else text[: MAX_LEN - 3] + "..."


class Discord:
    def __init__(self, token: str, channel_id: str, api: str = API):
        self._url = f"{api}/channels/{channel_id}/messages"
        self._headers = {
            "Authorization": f"Bot {token}",
            "User-Agent": "DiscordBot (plant-watering-system, 1.0)",
        }

    async def post(self, content: str) -> None:
        body = {"content": content, "allowed_mentions": {"parse": []}}
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(self._url, json=body, headers=self._headers)
                resp.raise_for_status()
        except httpx.HTTPError as e:
            log.warning("Discord message failed: %s", e)
