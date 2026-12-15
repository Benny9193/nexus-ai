"""Secret vault interface. Production uses the OS credential store (Windows Credential Manager)."""

from __future__ import annotations

from typing import Protocol

SERVICE_NAME = "NexusAI"
ANTHROPIC_API_KEY = "anthropic_api_key"


class VaultError(Exception):
    """The OS credential store could not be used."""


class SecretVault(Protocol):
    def get(self, name: str) -> str | None: ...

    def set(self, name: str, value: str) -> None: ...

    def delete(self, name: str) -> None: ...


class KeyringVault:
    """Stores secrets with `keyring` (Credential Manager / DPAPI on Windows)."""

    def __init__(self, service: str = SERVICE_NAME) -> None:
        self._service = service

    def get(self, name: str) -> str | None:
        import keyring
        from keyring.errors import KeyringError

        try:
            return keyring.get_password(self._service, name)
        except KeyringError as exc:
            raise VaultError("Could not read from the Windows credential store.") from exc

    def set(self, name: str, value: str) -> None:
        import keyring
        from keyring.errors import KeyringError

        try:
            keyring.set_password(self._service, name, value)
        except KeyringError as exc:
            raise VaultError("Could not write to the Windows credential store.") from exc

    def delete(self, name: str) -> None:
        import keyring
        from keyring.errors import KeyringError, PasswordDeleteError

        try:
            keyring.delete_password(self._service, name)
        except PasswordDeleteError:
            return  # nothing stored
        except KeyringError as exc:
            raise VaultError("Could not update the Windows credential store.") from exc
