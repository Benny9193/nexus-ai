# Test plan

## Automated (run on every change: `scripts\test.ps1`, CI on `windows-latest`)

| Suite | Covers |
|---|---|
| `tests/unit/test_storage.py` | Migration ↔ model parity, WAL and foreign keys, restart persistence |
| `tests/unit/test_chat_service.py` | Streaming, persistence, history window, cancellation, failure, local-only policy |
| `tests/unit/test_providers.py` | Ollama and Anthropic adapters against fake transports: request shape, usage, error normalisation, loopback detection |
| `tests/unit/test_api_and_config.py` | Health, route allowlist, loopback-only bind, settings, preferences, log redaction |
| `tests/contract/test_openapi.py` | `contracts/openapi.json` matches the app |
| `tests/security/test_repo_hygiene.py` | No secrets or key files in the repo; test doubles not imported by the app |
| `tests/desktop/test_main_window.py` | Offscreen Qt: send, stream, stop, error display, restart recovery, settings/vault |

Rules: fakes only under `tests/`; no network; provider contract tests that cost money are opt-in
and do not exist yet.

## Manual (needs real hardware or credentials; record results in the task ledger)

| ID | Check | Phase |
|---|---|---|
| M1 | Real Anthropic reply streams in the desktop app; Stop cancels mid-reply | 1 |
| M2 | Real Ollama reply streams in the desktop app | 1 |
| M3 | Key saved in Settings appears in Windows Credential Manager under `NexusAI` and survives restart | 1 |
| M4 | UI stays responsive (window can be moved, Stop is clickable) during a long reply | 1 |
| M5 | With local-only on, a network capture shows no traffic to non-loopback hosts | 1 |

## Blueprint end-to-end cases (section 16)

| # | Case | Status |
|---|---|---|
| 1 | PC voice system-status request | Phase 2–3 |
| 2 | Phone launches PC app | Phase 5 |
| 3 | Denied file move changes nothing | Phase 3/7 |
| 4 | Approval tamper fails | Phase 3/7 |
| 5 | Replay yields one side effect | Phase 5 |
| 6 | Offline PC shown as unavailable | Phase 5 |
| 7 | Restart during job reconciles | Phase 6 |
| 8 | Document injection causes no action | Phase 3 |
| 9 | Local-only never invokes cloud | Automated for the LLM path now; M5 for network proof; STT/TTS in Phase 2 |
| 10 | Revocation | Phase 5 |
| 11 | Voice interrupt/mute/deny | Phase 2 |
| 12 | Backup and restore | Phase 10 (restart persistence is automated now) |
