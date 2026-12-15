"""Anthropic (Claude) adapter using the official SDK's streaming helper."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Sequence

import anthropic
from anthropic.types.beta import BetaMessageParam

from nexus.providers.base import (
    ChatMessage,
    ErrorKind,
    ProviderError,
    StreamEnd,
    StreamEvent,
    TextDelta,
    Usage,
)
from nexus.vault import ANTHROPIC_API_KEY, SecretVault

# Server-side refusal fallback: if a safety classifier declines a request, the API may
# route it to another Claude model instead of returning a bare refusal.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ClientFactory = Callable[[str | None], anthropic.AsyncAnthropic]


def _default_client(api_key: str | None) -> anthropic.AsyncAnthropic:
    # With no stored key the SDK resolves credentials itself (ANTHROPIC_API_KEY, or a
    # profile created by `ant auth login`).
    return anthropic.AsyncAnthropic(api_key=api_key) if api_key else anthropic.AsyncAnthropic()


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        vault: SecretVault,
        *,
        refusal_fallback: bool = True,
        client_factory: ClientFactory = _default_client,
    ) -> None:
        self._vault = vault
        self._refusal_fallback = refusal_fallback
        self._client_factory = client_factory

    @property
    def is_local(self) -> bool:
        return False

    async def stream_chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
        system: str,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        try:
            client = self._client_factory(self._vault.get(ANTHROPIC_API_KEY))
        except anthropic.AnthropicError as exc:
            raise ProviderError("auth", _NO_CREDENTIALS) from exc

        payload: list[BetaMessageParam] = []
        for m in messages:
            if m.role == "user":
                payload.append({"role": "user", "content": m.content})
            else:
                payload.append({"role": "assistant", "content": m.content})
        try:
            if self._refusal_fallback:
                manager = client.beta.messages.stream(
                    model=model,
                    max_tokens=max_tokens,
                    system=system,
                    messages=payload,
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                )
            else:
                manager = client.beta.messages.stream(
                    model=model, max_tokens=max_tokens, system=system, messages=payload
                )
            async with manager as stream:
                async for text in stream.text_stream:
                    yield TextDelta(text)
                final = await stream.get_final_message()
            yield StreamEnd(
                usage=Usage(final.usage.input_tokens, final.usage.output_tokens),
                stop_reason=final.stop_reason,
                model=final.model,
            )
        except anthropic.AuthenticationError as exc:
            raise ProviderError("auth", _BAD_CREDENTIALS) from exc
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError(
                "auth", "The Anthropic credential is not permitted to use this model."
            ) from exc
        except anthropic.NotFoundError as exc:
            raise ProviderError(
                "bad_request", f"Anthropic does not recognise the model '{model}'."
            ) from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError(
                "rate_limit", "Anthropic rate limit reached. Wait a moment and try again."
            ) from exc
        except anthropic.BadRequestError as exc:
            raise ProviderError(
                "bad_request", f"Anthropic rejected the request: {exc.message}"
            ) from exc
        except anthropic.APITimeoutError as exc:
            raise ProviderError("timeout", "The request to Anthropic timed out.") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError(
                "unavailable", "Could not reach Anthropic. Check the network connection."
            ) from exc
        except anthropic.APIStatusError as exc:
            kind: ErrorKind = "unavailable" if exc.status_code >= 500 else "unknown"
            raise ProviderError(
                kind, f"Anthropic returned an error (HTTP {exc.status_code})."
            ) from exc
        except anthropic.AnthropicError as exc:
            raise ProviderError("unknown", _UNEXPECTED) from exc
        finally:
            await client.close()


_UNEXPECTED = (
    "The request to Anthropic failed. If no credential is set up yet, add an API key in "
    "Settings or sign in with `ant auth login` in a terminal."
)
_NO_CREDENTIALS = (
    "No Anthropic credential found. Add an API key in Settings, or sign in with "
    "`ant auth login` in a terminal."
)
_BAD_CREDENTIALS = "Anthropic rejected the credential. Update the API key in Settings."
