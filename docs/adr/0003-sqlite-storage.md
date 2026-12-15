# ADR 0003 — SQLite storage, synchronous access, hand-written migrations

Status: accepted (2026-12-13)

## Decision

- SQLite in WAL mode on the local disk, `foreign_keys=ON`, `busy_timeout=5000`, at
  `%LOCALAPPDATA%\NexusAI\nexus.db` (override with `NEXUS_DATA_DIR`).
- Synchronous SQLAlchemy sessions. Writes are single-row and short, and no database call runs on
  the UI thread during streaming. Revisit if job queues (Phase 6) need async access.
- Alembic revisions are written by hand and run programmatically at start-up. A test compares the
  migrated schema with the ORM metadata so they cannot drift.
- Phase 0 creates `users`, `conversations`, `messages`, `provider_usage`. Other blueprint tables
  (`devices`, `jobs`, `tool_runs`, `approvals`, `memories`, `workflows`, `artifacts`,
  `audit_events`) are added by the phase that first uses them.

## Deviations from the blueprint table (deliberate)

- `messages.seq` gives a stable per-conversation order independent of clock resolution.
- `messages.status` (`complete` / `cancelled` / `failed`) and `messages.stop_reason` record what
  actually happened to a reply.
- `provider_usage.message_id` stands in for `job_id` until jobs exist (Phase 6).
- Timestamps are stored as naive UTC because SQLite has no timezone type.
