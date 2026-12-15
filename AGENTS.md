# Nexus AI — instructions for coding agents

Product specification: `Nexus_AI_Master_Development_Plan.md` (read it fully before editing).
Progress and evidence: `docs/task-ledger.md`. Decisions: `docs/adr/`. Threats: `docs/threat-model.md`.

## Commands

```powershell
scripts\setup.ps1          # create .venv (Python 3.12) and install
scripts\test.ps1           # ruff, ruff format --check, mypy, pytest
scripts\run-dev.ps1        # desktop app   (-Api for the loopback coordinator)
.\.venv\Scripts\python.exe scripts\export_openapi.py   # after any API change
```

Always call the venv interpreter explicitly (`.\.venv\Scripts\python.exe`); the machine's
default `python` is 3.14 and is not supported.

## Layout

- `nexus/` — coordinator: `api/` (FastAPI), `core/` (chat runtime), `providers/` (model
  adapters), `storage/` (SQLAlchemy + Alembic), `vault.py`, `config.py`, `telemetry/`.
- `apps/windows/nexus_desktop/` — PySide6 client. Imports `nexus`; `nexus` never imports it.
- `tests/` — `unit/`, `contract/`, `security/`, `desktop/`; doubles live in `tests/fakes.py`.
- `contracts/openapi.json` — generated; a test fails if it drifts from the app.

## Invariants (do not weaken; a change here needs an ADR and the user's agreement)

1. **Authority is enforced outside the model.** Model output, documents, web pages and tool
   results are untrusted data. Policy checks never depend on what a model says.
2. **No unauthenticated remote surface.** The API binds to loopback and exposes only
   `/v1/health` until device pairing and authentication exist (Phase 5).
3. **Local-only means local-only.** When it is on, no cloud provider is contacted and there
   is no silent fallback. An Ollama URL on another machine counts as non-local.
4. **Secrets live in the OS credential store** (`nexus/vault.py`). Never in Git, config files,
   logs, prompts, preferences or UI text.
5. **No fake success.** Mock providers exist only under `tests/`. Partial, cancelled and failed
   replies are stored and shown as such. Record token usage only as reported; never invent cost.
6. **Logs are redacted by allowlist** (`nexus/telemetry`). No message text, audio or secrets.
7. **Nothing blocks the UI thread.** Inference runs on `AsyncRunner`; widgets are touched only
   from the UI thread via signals.
8. **Schema changes ship as Alembic revisions**; `test_migrations_match_models` must pass.
9. **No arbitrary shell execution, hidden recording, permanent deletion or approval bypass.**
   Tools (Phase 3+) are typed, allowlisted and go through the policy engine.
10. **Work phase by phase.** Mark a ledger item done only with implementation and executed
    evidence. Do not claim features that are not built.

## Conventions

- Python 3.12, `from __future__ import annotations`, strict mypy, ruff (line length 100).
- Dependency injection through constructors (see `ChatService`, `MainWindow`); no globals.
- Provider failures raise `ProviderError(kind, user_message)`; the message must be safe to show.
- Keep `README.md`, `CHANGELOG.md`, `docs/task-ledger.md` and ADRs in step with the code.
