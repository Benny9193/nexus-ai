"""Chat service: persist the turn, stream the reply, record what actually happened."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from nexus.config import Preferences
from nexus.providers.base import ChatMessage, ProviderError, StreamEnd, TextDelta, Usage
from nexus.providers.registry import ProviderResolver, enforce_local_only
from nexus.storage.repository import ConversationStore, MessageRecord

log = logging.getLogger(__name__)

LOCAL_DEVICE_ID = "local-desktop"


@dataclass(frozen=True)
class ReplyDelta:
    text: str


@dataclass(frozen=True)
class ReplyCompleted:
    message_id: str
    stop_reason: str | None
    usage: Usage
    provider: str
    model: str


ChatEvent = ReplyDelta | ReplyCompleted


class ChatService:
    def __init__(
        self,
        store: ConversationStore,
        resolve_provider: ProviderResolver,
        load_prefs: Callable[[], Preferences],
    ) -> None:
        self._store = store
        self._resolve_provider = resolve_provider
        self._load_prefs = load_prefs

    async def stream_reply(
        self, conversation_id: str, user_text: str, *, device_id: str = LOCAL_DEVICE_ID
    ) -> AsyncIterator[ChatEvent]:
        """Save the user's message, then stream the assistant reply.

        The user message is persisted before any provider is contacted. A reply that is
        cancelled or fails part-way is persisted with that status, so history never shows
        a partial answer as complete. Raises ProviderError on failure and
        asyncio.CancelledError on cancellation.
        """
        text = user_text.strip()
        if not text:
            raise ValueError("message is empty")

        self._store.add_message(conversation_id, "user", text, device_id=device_id)
        prefs = self._load_prefs()
        provider = self._resolve_provider(prefs)
        enforce_local_only(prefs, provider)
        model = prefs.model_for(prefs.provider)
        history = _build_history(
            self._store.get_messages(conversation_id), prefs.max_history_messages
        )

        parts: list[str] = []
        end: StreamEnd | None = None
        try:
            async for event in provider.stream_chat(
                history, model=model, system=prefs.system_prompt, max_tokens=prefs.max_output_tokens
            ):
                if isinstance(event, TextDelta):
                    parts.append(event.text)
                    yield ReplyDelta(event.text)
                else:
                    end = event
        except (asyncio.CancelledError, GeneratorExit):
            # Cancelled mid-request, or the consumer stopped iterating.
            self._save_partial(conversation_id, parts, "cancelled")
            raise
        except ProviderError as exc:
            self._save_partial(conversation_id, parts, "failed")
            log.warning(
                "provider request failed",
                extra={
                    "conversation_id": conversation_id,
                    "provider": provider.name,
                    "model": model,
                    "error_kind": exc.kind,
                },
            )
            raise

        if end is None:
            self._save_partial(conversation_id, parts, "failed")
            raise ProviderError("protocol", "The provider ended the response unexpectedly.")

        saved = self._store.add_message(
            conversation_id, "assistant", "".join(parts), stop_reason=end.stop_reason
        )
        self._store.record_usage(
            saved.id,
            provider=provider.name,
            model=end.model,
            input_tokens=end.usage.input_tokens,
            output_tokens=end.usage.output_tokens,
        )
        yield ReplyCompleted(saved.id, end.stop_reason, end.usage, provider.name, end.model)

    def _save_partial(self, conversation_id: str, parts: list[str], status: str) -> None:
        content = "".join(parts)
        if content:
            self._store.add_message(conversation_id, "assistant", content, status=status)


def _build_history(records: list[MessageRecord], limit: int) -> list[ChatMessage]:
    """Most recent messages with content, starting at a user turn."""
    usable = [r for r in records if r.content and r.role in ("user", "assistant")]
    window = usable[-limit:]
    while window and window[0].role != "user":
        window = window[1:]
    return [
        ChatMessage(role="user" if r.role == "user" else "assistant", content=r.content)
        for r in window
    ]
