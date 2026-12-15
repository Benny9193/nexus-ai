"""Ollama adapter (local inference over the Ollama HTTP API)."""

from __future__ import annotations

import ipaddress
import json
from collections.abc import AsyncIterator, Sequence
from urllib.parse import urlsplit

import httpx

from nexus.providers.base import (
    ChatMessage,
    ProviderError,
    StreamEnd,
    StreamEvent,
    TextDelta,
    Usage,
)


def is_loopback_url(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    @property
    def is_local(self) -> bool:
        # An Ollama server on another machine is not "local": prompts would leave this PC.
        return is_loopback_url(self._base_url)

    async def stream_chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
        system: str,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        body = {
            "model": model,
            "stream": True,
            "messages": [
                {"role": "system", "content": system},
                *({"role": m.role, "content": m.content} for m in messages),
            ],
        }
        timeout = httpx.Timeout(connect=5.0, read=300.0, write=30.0, pool=5.0)
        try:
            async with (
                httpx.AsyncClient(
                    base_url=self._base_url, timeout=timeout, transport=self._transport
                ) as client,
                client.stream("POST", "/api/chat", json=body) as response,
            ):
                if response.status_code == 404:
                    raise ProviderError(
                        "bad_request",
                        f"Ollama does not have the model '{model}'. Run: ollama pull {model}",
                    )
                if response.status_code >= 400:
                    raise ProviderError(
                        "unavailable", f"Ollama returned an error (HTTP {response.status_code})."
                    )
                ended = False
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ProviderError(
                            "protocol", "Ollama sent a response that could not be read."
                        ) from exc
                    if not isinstance(chunk, dict):
                        raise ProviderError(
                            "protocol", "Ollama sent a response that could not be read."
                        )
                    if chunk.get("error"):
                        raise ProviderError("unavailable", "Ollama reported an error.")
                    text = (chunk.get("message") or {}).get("content") or ""
                    if text:
                        yield TextDelta(text)
                    if chunk.get("done"):
                        ended = True
                        yield StreamEnd(
                            usage=Usage(
                                _int_or_none(chunk.get("prompt_eval_count")),
                                _int_or_none(chunk.get("eval_count")),
                            ),
                            stop_reason=chunk.get("done_reason"),
                            model=str(chunk.get("model") or model),
                        )
                        break
                if not ended:
                    raise ProviderError("protocol", "Ollama ended the response unexpectedly.")
        except httpx.ConnectError as exc:
            raise ProviderError(
                "unavailable",
                f"Ollama is not reachable at {self._base_url}. Install and start Ollama, "
                "or choose another provider in Settings.",
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout", "Ollama did not respond in time.") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("unavailable", "The connection to Ollama failed.") from exc


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None
