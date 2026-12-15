"""Run the coordinator API. Loopback only until authenticated remote access exists (Phase 5)."""

from __future__ import annotations

import ipaddress

from nexus.config import Settings


class RemoteBindRefused(RuntimeError):
    pass


def require_loopback(host: str) -> None:
    if host == "localhost":
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise RemoteBindRefused(
        f"Refusing to listen on '{host}': the API has no remote authentication yet, "
        "so it binds to loopback only."
    )


def main() -> None:
    import uvicorn

    from nexus.api.app import create_app
    from nexus.storage.db import create_db_engine, run_migrations
    from nexus.telemetry import configure_logging

    settings = Settings()
    require_loopback(settings.api_host)
    configure_logging(settings.log_dir, settings.log_level)
    engine = create_db_engine(settings.db_path)
    run_migrations(engine)
    uvicorn.run(create_app(engine), host=settings.api_host, port=settings.api_port)


if __name__ == "__main__":
    main()
