"""All settings, read from environment variables (see deploy/.env.example)."""

from functools import cached_property
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ESP32 running firmware/plant-waterer.yaml
    esp_host: str
    esp_port: int = 6053
    esp_api_key: str  # same value as api_key in firmware/secrets.yaml

    timezone: str = "America/Los_Angeles"
    db_path: Path = Path("/data/plants.db")
    history_limit: int = 30  # runs shown on the page

    # Discord: post a summary after every watering. Leave empty to disable.
    discord_bot_token: str = ""
    discord_channel_id: str = ""

    # Cloudflare Access (Zero Trust). Every request must carry a valid Access token.
    cf_access_team_domain: str = ""  # e.g. myteam.cloudflareaccess.com
    cf_access_aud: str = ""  # Application Audience (AUD) tag
    auth_disabled: bool = False  # only for running locally

    @model_validator(mode="after")
    def _check_auth(self) -> "Settings":
        if not self.auth_disabled and not (self.cf_access_team_domain and self.cf_access_aud):
            raise ValueError(
                "Set CF_ACCESS_TEAM_DOMAIN and CF_ACCESS_AUD, or AUTH_DISABLED=true for local use"
            )
        return self

    @property
    def discord_enabled(self) -> bool:
        return bool(self.discord_bot_token and self.discord_channel_id)

    @cached_property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)
