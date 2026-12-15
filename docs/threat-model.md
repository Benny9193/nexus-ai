# Threat model

Scope: what is built today (Phases 0–1: local desktop conversation). Each later phase must
extend this document before its code merges. Blueprint section 12 lists the full target set.

## Assets

Conversation history (SQLite), provider API key (Credential Manager), preferences, logs.

## Trust boundaries

1. User ↔ desktop UI (same Windows session).
2. Application ↔ model provider (local Ollama over loopback, or Anthropic over TLS).
3. Application ↔ local disk and OS credential store.
4. Loopback API ↔ other local processes.

## Threats and controls in place

| Threat | Control | Evidence |
|---|---|---|
| Data sent to a cloud service without consent | Local-only default; enforced in `ChatService` before any provider call; remote Ollama counts as non-local; no fallback | `test_local_only_never_calls_a_cloud_provider`, `test_local_only_blocks_anthropic_and_remote_ollama` |
| API key leaks via repo, config, logs or UI | Key only in Credential Manager; password-echo field cleared on save; error messages never include it; log allowlist | `test_settings_key_goes_to_vault_and_is_never_displayed`, `test_anthropic_errors_are_normalized`, `test_no_secret_material_in_repo`, `test_log_formatter_drops_unlisted_fields` |
| Another local process drives the assistant through the API | Health is the only route; non-loopback bind refused | `test_health_is_the_only_route`, `test_remote_bind_refused` |
| Model output injects markup into the UI | Transcript uses plain-text insertion only | `test_model_output_is_not_rendered_as_html` |
| Prompt injection causes actions | No tools exist yet; the system prompt states this so the model does not claim actions | n/a until Phase 3 |
| Partial or failed output mistaken for a complete answer | `status` persisted and rendered (`[stopped]`, `[interrupted by an error]`); truncated provider streams are errors | `test_cancellation_saves_partial_reply_as_cancelled`, `test_ollama_truncated_stream_is_an_error_not_success` |
| Database corruption / orphaned rows | WAL, foreign keys enforced, transactional writes | `test_wal_and_foreign_keys_enabled`, `test_foreign_keys_are_enforced` |
| Runaway cost | `max_output_tokens` cap; bounded history window; SDK retry default (2), no extra retry loop | config defaults |

## Residual risks (accepted for now)

- Conversation history is stored unencrypted in the user profile. Anyone with access to the
  unlocked Windows account, or malware running as the user, can read it and can read the stored
  API key through the credential store.
- With local-only off, message text is sent to Anthropic under that account's data terms.
- No spend cap beyond per-request output tokens; a per-day budget arrives with jobs (Phase 6).
- Local Ollama models are whatever the user has pulled; their provenance is not verified.

## Not yet built (controls must land with the feature)

Voice capture indicators and retention (Phase 2); tool policy, approvals bound to canonical
arguments, path canonicalisation (Phase 3); pairing, device credentials, TLS, revocation, replay
protection (Phase 5); audit log, emergency stop (Phases 3–6).
