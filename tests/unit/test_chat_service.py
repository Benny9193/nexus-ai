from __future__ import annotations

import asyncio

import pytest
from fakes import FakeProvider

from nexus.config import Preferences
from nexus.core.chat import ChatEvent, ChatService, ReplyCompleted, ReplyDelta
from nexus.providers.base import ChatMessage, ProviderError
from nexus.storage.repository import ConversationStore


def make_service(
    store: ConversationStore, provider: FakeProvider, prefs: Preferences | None = None
) -> ChatService:
    effective = prefs or Preferences()
    return ChatService(store, lambda _prefs: provider, lambda: effective)


async def collect(service: ChatService, conversation_id: str, text: str) -> list[ChatEvent]:
    return [event async for event in service.stream_reply(conversation_id, text)]


async def test_streams_and_persists_reply(store: ConversationStore) -> None:
    provider = FakeProvider()
    service = make_service(store, provider)
    conv = store.create_conversation()

    events = await collect(service, conv.id, "  Say hello  ")

    assert [e.text for e in events if isinstance(e, ReplyDelta)] == ["Hello", ", ", "world."]
    done = events[-1]
    assert isinstance(done, ReplyCompleted)
    assert (done.usage.input_tokens, done.usage.output_tokens) == (11, 7)
    messages = store.get_messages(conv.id)
    assert [(m.role, m.content, m.status) for m in messages] == [
        ("user", "Say hello", "complete"),
        ("assistant", "Hello, world.", "complete"),
    ]
    assert messages[1].id == done.message_id


async def test_sends_prior_turns_as_history(store: ConversationStore) -> None:
    provider = FakeProvider(["ok"])
    service = make_service(store, provider)
    conv = store.create_conversation()

    await collect(service, conv.id, "first")
    await collect(service, conv.id, "second")

    assert provider.calls[1]["messages"] == [
        ChatMessage("user", "first"),
        ChatMessage("assistant", "ok"),
        ChatMessage("user", "second"),
    ]


async def test_history_window_starts_with_user_turn(store: ConversationStore) -> None:
    provider = FakeProvider(["ok"])
    service = make_service(store, provider, Preferences(max_history_messages=2))
    conv = store.create_conversation()

    await collect(service, conv.id, "first")
    await collect(service, conv.id, "second")

    # Window of 2 would be [assistant "ok", user "second"]; the leading assistant is dropped.
    assert provider.calls[1]["messages"] == [ChatMessage("user", "second")]


async def test_cancellation_saves_partial_reply_as_cancelled(store: ConversationStore) -> None:
    provider = FakeProvider(["partial ", "never", "sent"], delay=0.05)
    service = make_service(store, provider)
    conv = store.create_conversation()
    first_delta = asyncio.Event()

    async def run() -> None:
        async for event in service.stream_reply(conv.id, "go"):
            if isinstance(event, ReplyDelta):
                first_delta.set()

    task = asyncio.create_task(run())
    await asyncio.wait_for(first_delta.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    messages = store.get_messages(conv.id)
    assert [(m.role, m.content, m.status) for m in messages] == [
        ("user", "go", "complete"),
        ("assistant", "partial ", "cancelled"),
    ]


async def test_provider_failure_saves_partial_as_failed(store: ConversationStore) -> None:
    provider = FakeProvider(["some ", "text"], fail_after=1)
    service = make_service(store, provider)
    conv = store.create_conversation()

    with pytest.raises(ProviderError):
        await collect(service, conv.id, "go")

    messages = store.get_messages(conv.id)
    assert [(m.role, m.content, m.status) for m in messages] == [
        ("user", "go", "complete"),
        ("assistant", "some ", "failed"),
    ]


async def test_local_only_never_calls_a_cloud_provider(store: ConversationStore) -> None:
    provider = FakeProvider(local=False)
    service = make_service(store, provider, Preferences(local_only=True))
    conv = store.create_conversation()

    with pytest.raises(ProviderError) as excinfo:
        await collect(service, conv.id, "hello")

    assert excinfo.value.kind == "policy"
    assert provider.calls == []
    assert [m.role for m in store.get_messages(conv.id)] == ["user"]


async def test_cloud_provider_allowed_when_local_only_is_off(store: ConversationStore) -> None:
    provider = FakeProvider(["hi"], local=False)
    service = make_service(store, provider, Preferences(local_only=False))
    conv = store.create_conversation()

    events = await collect(service, conv.id, "hello")

    assert isinstance(events[-1], ReplyCompleted)
    assert len(provider.calls) == 1


async def test_empty_message_is_rejected(store: ConversationStore) -> None:
    service = make_service(store, FakeProvider())
    conv = store.create_conversation()
    with pytest.raises(ValueError):
        await collect(service, conv.id, "   ")
    assert store.get_messages(conv.id) == []
