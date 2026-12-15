"""Test doubles. These exist only under tests/ and are never importable from the application."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence

from nexus.providers.base import (
    ChatMessage,
    ProviderError,
    StreamEnd,
    StreamEvent,
    TextDelta,
    Usage,
)


class FakeProvider:
    name = "fake"

    def __init__(
        self,
        chunks: Sequence[str] = ("Hello", ", ", "world."),
        *,
        local: bool = True,
        delay: float = 0.0,
        fail_after: int | None = None,
    ) -> None:
        self._chunks = list(chunks)
        self._local = local
        self._delay = delay
        self._fail_after = fail_after
        self.calls: list[dict[str, object]] = []

    @property
    def is_local(self) -> bool:
        return self._local

    async def stream_chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
        system: str,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        self.calls.append(
            {"messages": list(messages), "model": model, "system": system, "max_tokens": max_tokens}
        )
        for index, chunk in enumerate(self._chunks):
            if self._fail_after is not None and index == self._fail_after:
                raise ProviderError("unavailable", "fake provider failure")
            if self._delay:
                await asyncio.sleep(self._delay)
            yield TextDelta(chunk)
        yield StreamEnd(usage=Usage(11, 7), stop_reason="end_turn", model=model)


class InMemoryVault:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        self.values[name] = value

    def delete(self, name: str) -> None:
        self.values.pop(name, None)
