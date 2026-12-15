"""Typed settings (process/environment) and user preferences (persisted, non-secret)."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger(__name__)

ProviderName = Literal["ollama", "anthropic"]

DEFAULT_SYSTEM_PROMPT = (
    "You are Nexus, a personal assistant running on the user's Windows PC. "
    "In this build you can only converse: you have no tools and cannot read files, "
    "inspect the system or take any action on the computer. Never claim to have done so."
)


def _default_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "NexusAI"
    return Path.home() / ".local" / "share" / "NexusAI"


class Settings(BaseSettings):
    """Process-level settings. Override with NEXUS_* environment variables."""

    model_config = SettingsConfigDict(env_prefix="NEXUS_", extra="ignore")

    data_dir: Path = Field(default_factory=_default_data_dir)
    api_host: str = "127.0.0.1"
    api_port: int = 8765
    log_level: str = "INFO"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "nexus.db"

    @property
    def preferences_path(self) -> Path:
        return self.data_dir / "preferences.json"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"


class Preferences(BaseModel):
    """User-editable, non-secret preferences. Secrets live in the vault, never here."""

    provider: ProviderName = "ollama"
    # Local-only is the default: no request leaves this machine until the user turns it off.
    local_only: bool = True
    anthropic_model: str = "claude-opus-5-5"
    ollama_model: str = "llama3.2"
    ollama_base_url: str = "http://127.0.0.1:11434"
    max_output_tokens: int = Field(default=64000, ge=256, le=128000)
    max_history_messages: int = Field(default=40, ge=2, le=400)
    system_prompt: str = DEFAULT_SYSTEM_PROMPT

    def model_for(self, provider: ProviderName) -> str:
        return self.anthropic_model if provider == "anthropic" else self.ollama_model


def load_preferences(path: Path) -> Preferences:
    """Load preferences; a missing or invalid file yields safe defaults (local-only)."""
    if not path.exists():
        return Preferences()
    try:
        return Preferences.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, OSError, ValueError):
        log.warning("preferences file is unreadable; using defaults", extra={"path": str(path)})
        return Preferences()


def save_preferences(path: Path, prefs: Preferences) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(prefs.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(path)
