"""The checked-in contract must match the API. Regenerate with scripts/export_openapi.py."""

from __future__ import annotations

import json

from conftest import REPO_ROOT
from sqlalchemy import Engine

from nexus.api.app import create_app


def test_openapi_contract_is_current(engine: Engine) -> None:
    checked_in = json.loads((REPO_ROOT / "contracts" / "openapi.json").read_text(encoding="utf-8"))
    assert create_app(engine).openapi() == checked_in
