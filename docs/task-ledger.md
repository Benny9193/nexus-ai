# Task ledger

An item is **done** only when it is implemented and has executed evidence. Last updated 2026-12-13.

## Phase 0 — Foundation: gate PASSED

Exit criteria: clean checkout boots; health test passes; no secrets tracked.

| Item | Status | Evidence |
|---|---|---|
| Repo scaffold, `pyproject.toml`, venv on Python 3.12 | done | `uv venv --python 3.12` + `uv pip install -e ".[dev]"` succeeded; versions in `requirements.lock` |
| Lint, format, type check | done | `ruff check .` clean; `ruff format --check .` 46 files formatted; `mypy` strict, 27 files, no issues |
| SQLite + Alembic revision 0001 | done | `tests/unit/test_storage.py` (7 tests) |
| Typed settings, preferences, vault interface, redacted logs | done | `tests/unit/test_api_and_config.py` |
| Health endpoint and OpenAPI contract | done | Unit + contract tests; real HTTP: `GET http://127.0.0.1:8765/v1/health` → `{"status":"ok","version":"0.1.0","database":"ok"}` |
| Loopback-only API | done | `NEXUS_API_HOST=0.0.0.0` → `RemoteBindRefused` (run for real, and unit-tested) |
| Fake provider for tests only | done | `tests/fakes.py`; `test_application_code_does_not_import_test_doubles` |
| No secrets tracked | done | `tests/security/test_repo_hygiene.py` scans every file git would track |
| ADRs, threat model, test plan, prerequisites | done | `docs/` |
| CI workflow | written, **not yet run** | `.github/workflows/ci.yml`; no remote exists, so it has never executed |

Full suite on 2026-12-13: `pytest` → **60 passed**.

## Phase 1 — Desktop conversation: gate NOT YET PASSED

Exit criteria: user can type, get a **real** reply, restart and recover history.

| Item | Status | Evidence |
|---|---|---|
| Provider protocol, Anthropic adapter | implemented; verified against a fake transport only | `test_anthropic_*` check request shape, streaming, usage, error mapping. **No live call made** |
| Ollama adapter | implemented; verified against a fake transport only | `test_ollama_*`. Ollama is not installed on this machine |
| Local-only enforcement | done | `test_local_only_*` |
| Chat service: persist, stream, cancel, fail | done | `tests/unit/test_chat_service.py` (8 tests) |
| Desktop window: send, stream, Stop, history, Settings | done (offscreen Qt with a fake provider) | `tests/desktop/test_main_window.py` (6 tests) |
| Real window with production wiring | done for the failure path | `docs/evidence/phase1-real-window-ollama-unreachable.png`: real Windows Qt platform, real request to loopback Ollama, honest "not reachable" message |
| History survives restart | done | `test_history_survives_restart`, `test_send_streams_reply_and_history_survives_restart` |
| **Real reply from a real model in the desktop app** | **open — needs you** | Manual checks M1 or M2 in `docs/test-plan.md` |
| Key stored in Windows Credential Manager | open — manual check M3 | Tested with an in-memory vault only; the real credential store was not written to |
| UI stays responsive during a long real reply | open — manual check M4 | |

### To close the Phase 1 gate

Do one of: install Ollama and pull a model; or choose Claude in Settings, turn local-only off and
add an API key. Send a message, press Stop on a second one, restart the app and confirm both
conversations are there. Record the result here.

## Known limitations

- Assistant text is shown as plain text (no Markdown rendering).
- No conversation rename or delete in the UI.
- Reply waits can be long with Claude before the first text appears (thinking is not displayed).
- No spend cap beyond the per-reply output-token limit.
- OpenAI and Gemini adapters are not written.
- The desktop app does not start the coordinator API; nothing uses it yet besides health.

## Later phases — not started

| Phase | Blocked on |
|---|---|
| 2 Voice | Phase 1 gate; microphone; speech model licence review |
| 3 Windows tools | Phase 2 (first demo: "What is my computer's memory usage?") |
| 4 Android client | JDK and Android SDK not on PATH; physical phone |
| 5 Secure remote | Phases 3–4; Tailscale is installed but unconfigured for this |
| 6–10 | Sequential |
