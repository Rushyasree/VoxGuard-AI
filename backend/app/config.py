"""Application configuration and compliance prototype disclaimers."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_ROOT / "data" / "voxguard_audits.db"
DEFAULT_POLICIES_PATH = BACKEND_ROOT / "app" / "policies" / "default_policies.json"

PROTOTYPE_DISCLAIMER = (
    "PROTOTYPE DISCLAIMER: VoxGuard AI is an engineering prototype using configurable "
    "demonstration rules. It is NOT a certified regulatory or legal compliance system. "
    "These rules do not detect every possible policy violation, and an outcome of "
    "'no_violation_detected' indicates only that configured checks did not trigger — "
    "it does NOT prove safety or compliance."
)


class Settings(BaseSettings):
    """Runtime settings for the VoxGuard FastAPI backend."""

    app_name: str = "VoxGuard Safety & Compliance API"
    app_version: str = "0.2.0-prototype"
    database_path: str = str(DEFAULT_DB_PATH)
    policies_path: str = str(DEFAULT_POLICIES_PATH)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_prefix="VOXGUARD_",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
