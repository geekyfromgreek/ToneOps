"""Server-side application settings loaded from environment variables and .env."""

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_IST = timezone(timedelta(hours=5, minutes=30))


def compute_hackathon_day(start_date_iso: str, *, today: date | None = None) -> int:
    """Return 1-based hackathon day index in IST (Day 1 = start_date_iso)."""
    try:
        start = date.fromisoformat(start_date_iso)
    except ValueError:
        return 1
    current = today or datetime.now(_IST).date()
    return max(1, (current - start).days + 1)


class Settings(BaseSettings):
    """Configuration for the ToneOps FastAPI backend.

    Secrets are wrapped in SecretStr so they are redacted if settings are printed
    or logged accidentally.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ToneOps API"
    app_env: str = "dev"

    # Server-side Sarvam credentials (never sent to the browser)
    sarvam_api_key: SecretStr | None = Field(default=None, alias="SARVAM_API_KEY")
    sarvam_timeout_sec: float = Field(default=90.0, gt=0.0)

    # Configurable default model identifiers
    default_tts_model: str = "bulbul:v4-flash"
    default_stt_model: str = "saaras:v4"
    default_llm_model: str = "sarvam-105b"

    # Server-side alias for early-access TTS testing (never logged or returned to clients).
    beta_tts_model: SecretStr | None = Field(default=None, alias="TONEOPS_BETA_TTS_MODEL")
    beta_tts_default_speaker: str = Field(
        default="aparna_en_companion", alias="TONEOPS_BETA_TTS_SPEAKER"
    )

    # Credit breaker caps (1 credit = INR 1)
    # Cumulative daily cap: Day 1 = 80, Day 2 = 160, Day 3 = 240, etc. (capped at total_credit_budget).
    # Set TONEOPS_SESSION_CREDIT_CAP explicitly to override the automatic cumulative cap.
    hackathon_start_date: str = Field(default="2026-12-25", alias="TONEOPS_HACKATHON_START_DATE")
    daily_credit_cap: float = Field(default=80.0, ge=0.0, alias="TONEOPS_DAILY_CREDIT_CAP")
    session_credit_cap: float | None = Field(
        default=None, ge=0.0, alias="TONEOPS_SESSION_CREDIT_CAP"
    )
    total_credit_budget: float = Field(default=1000.0, ge=0.0, alias="TONEOPS_TOTAL_CREDIT_BUDGET")

    # Optional token guarding mutating/paid endpoints
    admin_token: SecretStr | None = Field(default=None, alias="TONEOPS_ADMIN_TOKEN")

    # Storage and optional observability / proxy cache
    database_url: str = Field(default="sqlite:///./data/toneops.db", alias="DATABASE_URL")
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_key: SecretStr | None = Field(default=None, alias="SUPABASE_KEY")
    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: SecretStr | None = Field(default=None, alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(default="https://cloud.langfuse.com", alias="LANGFUSE_HOST")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    cache_lookup_deadline_ms: float = Field(
        default=20.0, gt=0.0, alias="TONEOPS_CACHE_LOOKUP_DEADLINE_MS"
    )

    # Optional zero-credit self-ping to prevent free-tier hosts from idling
    keepalive_url: str = Field(default="", alias="TONEOPS_KEEPALIVE_URL")
    keepalive_interval_sec: int = Field(
        default=540, ge=60, alias="TONEOPS_KEEPALIVE_INTERVAL_SEC"
    )

    # Allowed frontend origins for CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    def hackathon_day(self, *, today: date | None = None) -> int:
        """Return the current 1-based hackathon day index in IST."""
        return compute_hackathon_day(self.hackathon_start_date, today=today)

    def effective_session_credit_cap(self, *, today: date | None = None) -> float:
        """Return the active credit cap: explicit override or cumulative Day 1..N cap."""
        if self.session_credit_cap is not None:
            return round(min(self.session_credit_cap, self.total_credit_budget), 4)
        day = self.hackathon_day(today=today)
        return round(min(self.daily_credit_cap * day, self.total_credit_budget), 4)

    def has_sarvam_key(self) -> bool:
        """Return True when a non-empty Sarvam API key is configured."""
        return bool(self.sarvam_api_key and self.sarvam_api_key.get_secret_value().strip())

    def has_beta_voice(self) -> bool:
        """Return True when the early-access beta voice alias is configured server-side."""
        return bool(self.beta_tts_model and self.beta_tts_model.get_secret_value().strip())

    def resolve_tts_model(self, requested_model: str) -> str:
        """Map public alias 'beta-voice' to its server-side model ID without exposing it."""
        if requested_model != "beta-voice":
            return requested_model
        if not self.has_beta_voice():
            raise RuntimeError("Beta voice model is not configured on this server.")
        assert self.beta_tts_model is not None
        return self.beta_tts_model.get_secret_value().strip()

    def get_sarvam_key(self) -> str:
        """Return the raw Sarvam API key or raise ValueError if missing."""
        if not self.has_sarvam_key():
            raise ValueError("SARVAM_API_KEY is not configured on the server.")
        assert self.sarvam_api_key is not None
        return self.sarvam_api_key.get_secret_value().strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance for dependency injection."""
    return Settings()
