# Changelog

## [Unreleased]

### Added — Phase 0 (foundation)

- Repository scaffold, `pyproject.toml`, ruff / mypy / pytest configuration, Windows CI workflow.
- Typed settings (`NEXUS_*`) and persisted, non-secret user preferences.
- Secret vault interface backed by Windows Credential Manager (`keyring`).
- SQLite storage (WAL, foreign keys) with Alembic revision `0001`: users, conversations,
  messages, provider_usage.
- Redacted JSON logging with an allowlist of fields.
- Coordinator API with `GET /v1/health`, loopback-only; checked-in OpenAPI contract.
- ADRs 0001–0004, threat model, test plan, prerequisites record, task ledger.

### Added — Phase 1 (desktop conversation, first slice)

- Provider protocol with Anthropic (cloud) and Ollama (local) streaming adapters.
- Local-only mode, on by default and enforced in the chat service.
- `ChatService`: persists the turn, streams the reply, records reported token usage, and stores
  cancelled or failed partial replies with their real status.
- PySide6 desktop client: conversation list, streaming transcript, Send / Stop, Settings with
  secure key entry, provider and local-only state always visible in the status bar.
- `scripts/phase1_evidence.py`: drives the real window against real Ollama (send, long reply,
  Stop, restart in a new process) and saves screenshots to `docs/evidence/`.

### Changed

- `scripts/setup.ps1` is safe to rerun: it reuses an existing `.venv` and reinstalls. Rerun it
  after moving the repository folder (the editable install stores absolute paths).
