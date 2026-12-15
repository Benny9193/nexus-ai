# Task ledger

An item is **done** only when it is implemented and has executed evidence. Last updated 2026-12-14.

## Phase 0 â€” Foundation: gate PASSED

Exit criteria: clean checkout boots; health test passes; no secrets tracked.

| Item | Status | Evidence |
|---|---|---|
| Repo scaffold, `pyproject.toml`, venv on Python 3.12 | done | `uv venv --python 3.12` + `uv pip install -e ".[dev]"` succeeded; versions in `requirements.lock` |
| Lint, format, type check | done | `ruff check .` clean; `ruff format --check .` 46 files formatted; `mypy` strict, 27 files, no issues |
| SQLite + Alembic revision 0001 | done | `tests/unit/test_storage.py` (7 tests) |
| Typed settings, preferences, vault interface, redacted logs | done | `tests/unit/test_api_and_config.py` |
| Health endpoint and OpenAPI contract | done | Unit + contract tests; real HTTP: `GET http://127.0.0.1:8765/v1/health` â†’ `{"status":"ok","version":"0.1.0","database":"ok"}` |
| Loopback-only API | done | `NEXUS_API_HOST=0.0.0.0` â†’ `RemoteBindRefused` (run for real, and unit-tested) |
| Fake provider for tests only | done | `tests/fakes.py`; `test_application_code_does_not_import_test_doubles` |
| No secrets tracked | done | `tests/security/test_repo_hygiene.py` scans every file git would track |
| ADRs, threat model, test plan, prerequisites | done | `docs/` |
| CI workflow | written, **not yet run** | Pushed to `github.com/Benny9193/nexus-ai`. Run 49433697307 (2026-12-15) never started: "account is locked due to a billing issue". No CI result exists yet |

Full suite on 2026-12-14: `pytest` â†’ **60 passed**.

## Phase 1 â€” Desktop conversation: gate PASSED (local Ollama path, 2026-12-14)

Exit criteria: user can type, get a **real** reply, restart and recover history.

| Item | Status | Evidence |
|---|---|---|
| Provider protocol, Anthropic adapter | implemented; verified against a fake transport only | `test_anthropic_*` check request shape, streaming, usage, error mapping. **No live call made** |
| Ollama adapter | done | `test_ollama_*`, plus real replies from Ollama 0.40.22 / `llama3.2` in the desktop app (below) |
| Local-only enforcement | done | `test_local_only_*` |
| Chat service: persist, stream, cancel, fail | done | `tests/unit/test_chat_service.py` (8 tests) |
| Desktop window: send, stream, Stop, history, Settings | done (offscreen Qt with a fake provider) | `tests/desktop/test_main_window.py` (6 tests) |
| Real window with production wiring | done for the failure path | `docs/evidence/phase1-real-window-ollama-unreachable.png`: real Windows Qt platform, real request to loopback Ollama, honest "not reachable" message |
| History survives restart | done | `test_history_survives_restart`, `test_send_streams_reply_and_history_survives_restart` |
| **Real reply from a real model in the desktop app** (M2) | done | `scripts/phase1_evidence.py run`: real Windows Qt platform, production wiring, default prefs (`ollama Â· llama3.2 Â· local only`). "What is the capital of France?" â†’ "Paris.", stored `complete`. `docs/evidence/phase1-real-ollama-reply.png` |
| Stop cancels a real reply mid-stream | done | Same run: Stop pressed during a long story; transcript ends `[stopped]`, partial reply (1,323 chars) stored `cancelled`. `phase1-real-ollama-stopped.png` |
| UI stays responsive during a long real reply (M4) | done (scripted) | Same run: window moved during streaming; a 20 ms UI-thread timer ticked 145 times in about 3 s, longest gap 46 ms; Stop enabled and clickable |
| History survives a real restart | done | `scripts/phase1_evidence.py reopen` in a **new process**: both conversations listed with statuses `complete` / `cancelled`. `phase1-real-ollama-after-restart.png` |
| Key stored in Windows Credential Manager (M3) | partly done | `KeyringVault` wrote a probe entry, `cmdkey /list` showed `LegacyGeneric:target=NexusAI`, a new process read it back, delete removed it. **Not yet done** through the Settings dialog with a real Anthropic key |
| Real Anthropic reply (M1) | open â€” needs an API key | No key is stored on this machine |

The scripted checks drive the real window with `QTest` clicks; nobody has done them by hand yet.
They ran against a throwaway `NEXUS_DATA_DIR`, not `%LOCALAPPDATA%\NexusAI`.

## Known limitations

- Assistant text is shown as plain text (no Markdown rendering).
- No conversation rename or delete in the UI.
- Reply waits can be long with Claude before the first text appears (thinking is not displayed).
- No spend cap beyond the per-reply output-token limit.
- OpenAI and Gemini adapters are not written.
- The desktop app does not start the coordinator API; nothing uses it yet besides health.

## Later phases â€” not started

| Phase | Blocked on |
|---|---|
| 2 Voice | Phase 1 gate; microphone; speech model licence review |
| 3 Windows tools | Phase 2 (first demo: "What is my computer's memory usage?") |
| 4 Android client | JDK and Android SDK not on PATH; physical phone |
| 5 Secure remote | Phases 3â€“4; Tailscale is installed but unconfigured for this |
| 6â€“10 | Sequential |
