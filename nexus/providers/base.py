"""Provider protocol, stream events and normalized errors."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

Role = Literal["user", "assistant"]
ErrorKind = Literal[
    "auth", "rate_limit", "unavailable", "timeout", "bad_request", "policy", "protocol", "unknown"
]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True)
class Usage:
    """Token counts as reported by the provider; None when the provider did not report them."""

    input_tokens: int | None
    output_tokens: int | None


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class StreamEnd:
    usage: Usage
    stop_reason: str | None
    model: str


StreamEvent = TextDelta | StreamEnd


class ProviderError(Exception):
    """A provider failure with a message that is safe to show the user (never contains secrets)."""

    def __init__(self, kind: ErrorKind, user_message: str) -> None:
        super().__init__(user_message)
        self.kind: ErrorKind = kind
        self.user_message = user_message


class ChatProvider(Protocol):
    name: str

    @property
    def is_local(self) -> bool:
        """True only when no request leaves this machine."""
        ...

    def stream_chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
        system: str,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        """Yield TextDelta events, then exactly one StreamEnd.

        Cancellation is task cancellation: the adapter must close its connection when cancelled.
        Failures raise ProviderError.
        """
        ...
