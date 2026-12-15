"""Adapter tests against transport-level fakes. No network, no API cost."""

from __future__ import annotations

import json

import anthropic
import httpx
import httpx2
import pytest
from fakes import InMemoryVault

from nexus.config import Preferences
from nexus.providers.anthropic_provider import FALLBACK_BETA, AnthropicProvider
from nexus.providers.base import ChatMessage, ProviderError, StreamEnd, StreamEvent, TextDelta
from nexus.providers.ollama_provider import OllamaProvider, is_loopback_url
from nexus.providers.registry import enforce_local_only, make_resolver
from nexus.vault import ANTHROPIC_API_KEY

MESSAGES = [ChatMessage("user", "Hi")]


async def run(provider: object, model: str = "m") -> list[StreamEvent]:
    stream = provider.stream_chat(MESSAGES, model=model, system="sys", max_tokens=100)  # type: ignore[attr-defined]
    return [event async for event in stream]


# ---- Ollama ------------------------------------------------------------------------


def ollama(handler: httpx.MockTransport) -> OllamaProvider:
    return OllamaProvider("http://127.0.0.1:11434", transport=handler)


async def test_ollama_streams_text_and_usage() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        lines = [
            {"model": "m", "message": {"role": "assistant", "content": "Hel"}, "done": False},
            {"model": "m", "message": {"role": "assistant", "content": "lo"}, "done": False},
            {
                "model": "m",
                "message": {"role": "assistant", "content": ""},
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 9,
                "eval_count": 2,
            },
        ]
        return httpx.Response(200, text="\n".join(json.dumps(line) for line in lines) + "\n")

    events = await run(ollama(httpx.MockTransport(handler)))

    assert [e.text for e in events if isinstance(e, TextDelta)] == ["Hel", "lo"]
    end = events[-1]
    assert isinstance(end, StreamEnd)
    assert (end.usage.input_tokens, end.usage.output_tokens, end.stop_reason) == (9, 2, "stop")
    assert seen["url"] == "http://127.0.0.1:11434/api/chat"
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["stream"] is True
    assert body["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Hi"},
    ]


async def test_ollama_unreachable_is_reported() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(ProviderError) as excinfo:
        await run(ollama(httpx.MockTransport(handler)))
    assert excinfo.value.kind == "unavailable"
    assert "not reachable" in excinfo.value.user_message


async def test_ollama_missing_model() -> None:
    transport = httpx.MockTransport(lambda _r: httpx.Response(404, json={"error": "not found"}))
    with pytest.raises(ProviderError) as excinfo:
        await run(ollama(transport), model="llama3.2")
    assert excinfo.value.kind == "bad_request"
    assert "ollama pull llama3.2" in excinfo.value.user_message


async def test_ollama_truncated_stream_is_an_error_not_success() -> None:
    line = json.dumps({"message": {"content": "partial"}, "done": False})
    transport = httpx.MockTransport(lambda _r: httpx.Response(200, text=line + "\n"))
    with pytest.raises(ProviderError) as excinfo:
        await run(ollama(transport))
    assert excinfo.value.kind == "protocol"


async def test_ollama_malformed_line_is_rejected() -> None:
    transport = httpx.MockTransport(lambda _r: httpx.Response(200, text="not json\n"))
    with pytest.raises(ProviderError) as excinfo:
        await run(ollama(transport))
    assert excinfo.value.kind == "protocol"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://127.0.0.1:11434", True),
        ("http://localhost:11434", True),
        ("http://[::1]:11434", True),
        ("http://192.168.1.20:11434", False),
        ("https://ollama.example.com", False),
        ("http://localhost.example.com:11434", False),
    ],
)
def test_loopback_detection(url: str, expected: bool) -> None:
    assert is_loopback_url(url) is expected
    assert OllamaProvider(url).is_local is expected


# ---- Anthropic ---------------------------------------------------------------------


def sse(events: list[dict[str, object]]) -> str:
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


STREAM = sse(
    [
        {
            "type": "message_start",
            "message": {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-5",
                "content": [],
                "stop_reason": None,
                "stop_sequence": None,
                "usage": {"input_tokens": 12, "output_tokens": 1},
            },
        },
        {
            "type": "content_block_start",
            "index": 0,
            "content_block": {"type": "text", "text": ""},
        },
        {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "text_delta", "text": "Hello"},
        },
        {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "text_delta", "text": " there"},
        },
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": "end_turn", "stop_sequence": None},
            "usage": {"output_tokens": 5},
        },
        {"type": "message_stop"},
    ]
)


def anthropic_provider(handler: httpx2.MockTransport, vault: InMemoryVault) -> AnthropicProvider:
    def factory(api_key: str | None) -> anthropic.AsyncAnthropic:
        return anthropic.AsyncAnthropic(
            api_key=api_key or "missing",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=handler),
        )

    return AnthropicProvider(vault, client_factory=factory)


async def test_anthropic_streams_text_usage_and_request_shape() -> None:
    vault = InMemoryVault()
    vault.set(ANTHROPIC_API_KEY, "test-key-from-vault")
    seen: dict[str, object] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["path"] = request.url.path
        # The SDK chooses the header; the stored key must be what it authenticates with.
        seen["credential"] = (
            request.headers.get("x-api-key") or request.headers.get("authorization") or ""
        )
        seen["beta"] = request.headers.get("anthropic-beta", "")
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, text=STREAM, headers={"content-type": "text/event-stream"})

    events = await run(anthropic_provider(httpx2.MockTransport(handler), vault), "claude-opus-5-5")

    assert [e.text for e in events if isinstance(e, TextDelta)] == ["Hello", " there"]
    end = events[-1]
    assert isinstance(end, StreamEnd)
    assert (end.usage.input_tokens, end.usage.output_tokens) == (12, 5)
    assert end.stop_reason == "end_turn"
    assert seen["path"] == "/v1/messages"
    assert "test-key-from-vault" in str(seen["credential"])
    assert FALLBACK_BETA in str(seen["beta"])
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["model"] == "claude-opus-5-5"
    assert body["system"] == "sys"
    assert body["stream"] is True
    assert body["fallbacks"] == "default"
    assert body["messages"] == [{"role": "user", "content": "Hi"}]


@pytest.mark.parametrize(
    ("status", "error_type", "kind"),
    [
        (401, "authentication_error", "auth"),
        (403, "permission_error", "auth"),
        (404, "not_found_error", "bad_request"),
        (429, "rate_limit_error", "rate_limit"),
        (400, "invalid_request_error", "bad_request"),
        (529, "overloaded_error", "unavailable"),
    ],
)
async def test_anthropic_errors_are_normalized(status: int, error_type: str, kind: str) -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            status, json={"type": "error", "error": {"type": error_type, "message": "nope"}}
        )

    vault = InMemoryVault()
    vault.set(ANTHROPIC_API_KEY, "secret-value-123")
    with pytest.raises(ProviderError) as excinfo:
        await run(anthropic_provider(httpx2.MockTransport(handler), vault))
    assert excinfo.value.kind == kind
    assert "secret-value-123" not in excinfo.value.user_message


async def test_anthropic_connection_failure() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no route", request=request)

    with pytest.raises(ProviderError) as excinfo:
        await run(anthropic_provider(httpx2.MockTransport(handler), InMemoryVault()))
    assert excinfo.value.kind == "unavailable"


# ---- Registry / policy -------------------------------------------------------------


def test_resolver_builds_the_selected_provider() -> None:
    resolve = make_resolver(InMemoryVault())
    assert resolve(Preferences(provider="ollama")).name == "ollama"
    assert resolve(Preferences(provider="anthropic", local_only=False)).name == "anthropic"


def test_local_only_blocks_anthropic_and_remote_ollama() -> None:
    resolve = make_resolver(InMemoryVault())
    cloud = Preferences(provider="anthropic", local_only=True)
    with pytest.raises(ProviderError):
        enforce_local_only(cloud, resolve(cloud))
    remote = Preferences(provider="ollama", ollama_base_url="http://10.0.0.5:11434")
    with pytest.raises(ProviderError):
        enforce_local_only(remote, resolve(remote))
    local = Preferences(provider="ollama")
    enforce_local_only(local, resolve(local))
