from functools import cached_property
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables; see deploy/.env.example."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    esp_host: str
    esp_port: int = 6053
    esp_api_key: str

    timezone: str = Field("America/Los_Angeles", validation_alias="TZ")
    db_path: Path = Path("/data/plants.db")
    history_limit: int = 30

    discord_bot_token: str = ""
    discord_channel_id: str = ""

    cf_access_team_domain: str = ""
    cf_access_aud: str = ""
    auth_disabled: bool = False

    @model_validator(mode="after")
    def _require_auth(self) -> "Settings":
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
