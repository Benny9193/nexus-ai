# ADR 0004 — Providers, credentials and local-only default

Status: accepted (2026-12-13)

## Decision

- Two adapters ship in Phase 1: **Anthropic** (cloud, official `anthropic` SDK) and **Ollama**
  (local HTTP API). OpenAI and Gemini adapters are deferred.
- **Local-only mode is on by default** and the default provider is Ollama. Enforcement is in
  `enforce_local_only`, called by `ChatService` before any provider is used; it does not depend
  on the UI. An Ollama address that is not loopback is treated as non-local.
- The Anthropic API key is stored with `keyring` (Windows Credential Manager). If no key is
  stored, the SDK resolves credentials itself (`ANTHROPIC_API_KEY`, or an `ant auth login`
  profile). Preferences (`preferences.json`) hold no secrets.
- Default Claude model: `claude-opus-5-5`, user-editable in Settings. Thinking and effort are left
  at the API defaults; no sampling parameters are sent.
- Anthropic requests opt in to server-side refusal fallback (`fallbacks="default"`, beta
  `server-side-fallback-2026-07-01`): if a safety classifier declines a request, the API may
  answer with another Claude model. The model that actually answered is what gets recorded in
  `provider_usage`. Set `refusal_fallback=False` on `AnthropicProvider` to turn it off.
- Only token counts reported by the provider are stored. `reported_cost` stays NULL; cost is not
  estimated.

## Consequences

Out of the box nothing leaves the machine, but a reply needs either Ollama installed or the user
explicitly choosing the cloud provider and turning local-only off.
