"""Build the configured provider and enforce local-only mode outside the model."""

from __future__ import annotations

from collections.abc import Callable

from nexus.config import Preferences
from nexus.providers.anthropic_provider import AnthropicProvider
from nexus.providers.base import ChatProvider, ProviderError
from nexus.providers.ollama_provider import OllamaProvider
from nexus.vault import SecretVault

ProviderResolver = Callable[[Preferences], ChatProvider]


def enforce_local_only(prefs: Preferences, provider: ChatProvider) -> None:
    """Refuse a non-local provider when local-only mode is on. There is no silent fallback."""
    if prefs.local_only and not provider.is_local:
        raise ProviderError(
            "policy",
            f"Local-only mode is on, so '{provider.name}' was not contacted. "
            "Turn off local-only mode in Settings to allow it.",
        )


def make_resolver(vault: SecretVault) -> ProviderResolver:
    def resolve(prefs: Preferences) -> ChatProvider:
        provider: ChatProvider
        if prefs.provider == "anthropic":
            provider = AnthropicProvider(vault)
        else:
            provider = OllamaProvider(prefs.ollama_base_url)
        return provider

    return resolve
