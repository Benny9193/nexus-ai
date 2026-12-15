# ADR 0002 — In-process coordinator for Phase 1; loopback API with health only

Status: accepted (2026-12-13)

## Context

The blueprint separates desktop UI and coordinator, and requires every route except minimal
health to be authenticated. Device authentication does not exist until Phase 5.

## Decision

- In Phase 1 the desktop client calls the coordinator's services (`ChatService`,
  `ConversationStore`) in-process, on a background asyncio loop (`AsyncRunner`).
- The FastAPI app exists and is runnable, but exposes only `GET /v1/health`. `nexus.api.server`
  refuses any non-loopback bind address.
- Conversation routes are added to the API together with authentication, not before.

## Consequences

No unauthenticated local port can read or drive conversations. The cost is that the API
conversation endpoints are deferred; `ChatService` is already transport-agnostic, so exposing it
later is additive. A test asserts that health is the only route.
