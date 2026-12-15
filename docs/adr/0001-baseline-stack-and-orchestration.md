# ADR 0001 — Baseline stack and deterministic orchestration

Status: accepted (2026-12-13)

## Context

The blueprint proposes Python 3.12, FastAPI, SQLite/SQLAlchemy/Alembic and PySide6, with a
deterministic orchestration loop before any graph framework.

## Decision

- Python 3.12 (pinned `>=3.12,<3.13`); the machine default (3.14) is not used.
- One repository, two importable packages: `nexus` (coordinator) and `nexus_desktop` (client).
  `nexus` must not import the client.
- A plain async loop in `nexus/core`. LangGraph is not adopted; revisit only when resumable
  multi-step workflows (Phase 9) show a concrete need.
- Provider adapters implement one small protocol (`nexus/providers/base.py`): an async stream of
  `TextDelta` then one `StreamEnd`; cancellation is task cancellation; failures are a normalized
  `ProviderError`.
- Dependencies are declared with lower bounds in `pyproject.toml`; the tested set is recorded in
  `requirements.lock`.

## Consequences

Small surface and easy testing with transport-level fakes. Tool calling is not part of the
protocol yet; it will be added in Phase 3 as a new event type rather than by changing the
existing ones.
