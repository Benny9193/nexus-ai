from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from nexus import __version__
from nexus.api.app import create_app
from nexus.api.server import RemoteBindRefused, require_loopback
from nexus.config import Preferences, Settings, load_preferences, save_preferences
from nexus.telemetry import JsonFormatter


def test_health_ok(engine: Engine) -> None:
    response = TestClient(create_app(engine)).get("/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__, "database": "ok"}


def test_health_is_the_only_route(engine: Engine) -> None:
    """No unauthenticated surface beyond health until device auth exists."""
    paths = {route.path for route in create_app(engine).routes}  # type: ignore[attr-defined]
    assert paths == {"/v1/health", "/openapi.json"}


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_loopback_hosts_allowed(host: str) -> None:
    require_loopback(host)


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "::", "example.com"])  # noqa: S104
def test_remote_bind_refused(host: str) -> None:
    with pytest.raises(RemoteBindRefused):
        require_loopback(host)


def test_settings_default_to_loopback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("NEXUS_DATA_DIR", str(tmp_path))
    settings = Settings()
    assert settings.api_host == "127.0.0.1"
    assert settings.db_path == tmp_path / "nexus.db"


def test_preferences_default_to_local_only(tmp_path: Path) -> None:
    prefs = load_preferences(tmp_path / "missing.json")
    assert prefs.local_only is True
    assert prefs.provider == "ollama"


def test_preferences_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "prefs" / "preferences.json"
    save_preferences(path, Preferences(provider="anthropic", local_only=False))
    loaded = load_preferences(path)
    assert (loaded.provider, loaded.local_only) == ("anthropic", False)


def test_corrupt_preferences_fall_back_to_safe_defaults(tmp_path: Path) -> None:
    path = tmp_path / "preferences.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_preferences(path) == Preferences()


def test_log_formatter_drops_unlisted_fields() -> None:
    record = logging.LogRecord("nexus", logging.INFO, __file__, 1, "event", None, None)
    record.provider = "ollama"
    record.content = "private message text"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["provider"] == "ollama"
    assert "content" not in payload
    assert "private message text" not in json.dumps(payload)
