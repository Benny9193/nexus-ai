"""Regenerate contracts/openapi.json from the application."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine

from nexus.api.app import create_app


def main() -> None:
    target = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"
    schema = create_app(create_engine("sqlite://")).openapi()
    target.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
