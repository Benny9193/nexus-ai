"""Desktop entry point: `python -m nexus_desktop`."""

from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from nexus.config import Preferences, Settings, load_preferences, save_preferences
    from nexus.core.chat import ChatService
    from nexus.providers.registry import make_resolver
    from nexus.storage.db import create_db_engine, run_migrations
    from nexus.storage.repository import ConversationStore
    from nexus.telemetry import configure_logging
    from nexus.vault import KeyringVault
    from nexus_desktop.main_window import MainWindow
    from nexus_desktop.runner import AsyncRunner

    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    configure_logging(settings.log_dir, settings.log_level)

    engine = create_db_engine(settings.db_path)
    run_migrations(engine)
    store = ConversationStore(engine)
    vault = KeyringVault()

    def load_prefs() -> Preferences:
        return load_preferences(settings.preferences_path)

    def save_prefs(prefs: Preferences) -> None:
        save_preferences(settings.preferences_path, prefs)

    chat = ChatService(store, make_resolver(vault), load_prefs)
    runner = AsyncRunner()

    app = QApplication(sys.argv)
    app.setApplicationName("Nexus AI")
    window = MainWindow(
        store=store,
        chat=chat,
        runner=runner,
        vault=vault,
        load_prefs=load_prefs,
        save_prefs=save_prefs,
    )
    window.show()
    try:
        return app.exec()
    finally:
        runner.stop()
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
