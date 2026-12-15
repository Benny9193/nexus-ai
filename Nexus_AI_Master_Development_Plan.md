# Nexus AI — Master Development Blueprint

**Version:** 1.0 | **Target platforms:** Windows 11 (x64), Android | **Working name:** Nexus AI

> Build a personal, voice-first AI operating layer that can converse naturally, understand context, and safely execute authorized tasks across a Windows computer and Android phone. This is an implementation specification intended for Claude Code or another coding agent, not a claim that the application already exists.

## 1. Product vision and scope

Nexus must support voice, text, and graphical interaction. A single user can start a conversation on a phone, dispatch a task to a paired PC, observe its progress, approve sensitive actions, and receive results on either device. The PC is the initial coordinator and execution host. Android is a native companion and can execute its own explicitly permitted local tools. Local operation is preferred; cloud AI is optional and configurable.

### Product principles

- Functional vertical slices before broad feature expansion; no fake controls, invented telemetry, or simulated success in production.
- Voice is a first-class interface, not the only interface. Every critical operation must also be accessible through text and UI.
- User authority is enforced outside the language model. Treat model output, documents, webpages, notifications, and tool results as untrusted inputs.
- Explicit permissions, visible microphone state, cancellable work, meaningful approvals, auditability and reversible operations wherever possible.
- Provider independence, graceful offline degradation, modular tools and open export formats.
- No subscription assumption: API access and billing are separate from consumer chatbot subscriptions.

### Non-goals for the first release

Multi-tenant SaaS, unrestricted autonomous shell access, arbitrary Android app control, continuous cloud audio upload, full remote desktop replacement, custom model training, and a public plugin marketplace. Do not circumvent OS protections or capture passwords or secure screens.

## 2. Requirements and development environment

| Component | Recommended baseline | Purpose |
|---|---|---|
| Windows | Windows 11 x64, standard user account | Desktop host |
| Android | Android 10+ initially; target the current supported SDK at implementation | Native companion |
| Python | 3.12, subject to dependency compatibility | Core, API and Windows tools |
| Desktop UI | PySide6 | Native Windows GUI |
| Android UI | Kotlin, Jetpack Compose, Material 3 | Native mobile interface |
| API | FastAPI, Pydantic, Uvicorn | Typed REST and WebSocket interfaces |
| Persistence | SQLite WAL, SQLAlchemy, Alembic | Durable single-user data |
| Audio | sounddevice/PortAudio, faster-whisper, optional cloud STT | Desktop capture and transcription |
| Speech output | Windows SAPI or Piper; Android TextToSpeech; optional cloud TTS | Spoken responses |
| Wake word | openWakeWord on desktop; evaluate Android-compatible engines | Optional activation |
| Android networking | OkHttp, Kotlin coroutines, Room, DataStore | Transport and local state |
| AI | Provider adapters for OpenAI, Anthropic, Gemini and Ollama | Reasoning and tool calls |
| Windows automation | subprocess, psutil, pywinauto/UI Automation, Windows APIs | Explicit local capabilities |
| Networking | Tailscale private network plus application authentication and HTTPS/WSS | Remote connectivity |
| Tests | pytest, pytest-asyncio, Qt test tools, JUnit, Android instrumentation | Verification |
| Packaging | PyInstaller or equivalent, signed installer when available; Gradle APK | Deployment |

Install Git, Python, VS Code or preferred IDE, Claude Code, Android Studio with SDK/platform tools, JDK supported by the chosen Android Gradle Plugin, and Windows build tools if native dependencies require them. Install Ollama only for local inference. Use a headset or microphone and a physical Android device for voice testing. Start with CPU-compatible speech models and benchmark before enabling GPU acceleration; do not assume CUDA or a dedicated GPU exists. Use pinned, compatible dependency versions and record licenses, hardware requirements, and installation steps after testing. The stack is a proposed baseline, not a verified current version matrix.

## 3. System architecture

```mermaid
flowchart TD
  W[Windows desktop UI] --> C[Coordinator API and agent runtime]
  A[Android companion] -->|Authenticated HTTPS/WSS| C
  W --> V[Local audio pipeline]
  A --> M[Mobile audio pipeline]
  V --> C
  M --> C
  C --> P[Policy and approval engine]
  P --> R[Tool router]
  R --> X[Windows executor]
  R -->|Paired device command| Y[Android executor]
  C --> L[Model provider adapters]
  C --> D[SQLite and artifact storage]
  C --> E[Event stream and scheduler]
  E --> W
  E --> A
```

### Process boundaries

- Desktop UI: presentation, audio interaction, tray icon, approval dialogs. Never block the UI thread on inference or tool execution.
- Coordinator: sessions, model routing, plans, authorization, job state, storage and device registry. Bind to loopback by default; remote listener requires explicit setup.
- Executor: typed, allowlisted tools in the logged-in user's session. Do not use an elevated service for routine desktop actions. Windows Session 0 services cannot reliably interact with the interactive desktop.
- Mobile: native UI and local audio, offline drafts, permission manager, secure device identity, local tool execution while OS conditions permit.
- Optional relay: later deployment for NAT traversal or notifications; avoid exposing the PC directly through router port forwarding. The initial design needs no public relay.

### Command lifecycle

1. Capture input, generate request ID, identify source device and session.
2. Transcribe if necessary; display transcript and allow correction.
3. Select intent and target device; retrieve minimal permitted context.
4. Generate a typed tool proposal or direct conversational answer.
5. Validate schema, permissions, target availability, paths, risk, budgets and approval requirements.
6. Ask the user to confirm the exact action where required.
7. Execute through the registered adapter; emit progress and cancellation state.
8. Persist outcome and return evidence of what happened, including errors or partial results.
9. Speak a concise response if voice output is enabled; show full details in UI.

## 4. Repository structure

```text
nexus-ai/
  CLAUDE.md                     # Coding-agent instructions and invariants
  README.md                     # Setup, run, test and troubleshooting
  pyproject.toml
  .env.example                  # Names only, never real secrets
  .gitignore
  apps/
    windows/                    # PySide6 desktop client and tray
    android/                    # Gradle/Kotlin application
  nexus/
    api/                        # REST, WebSocket, middleware
    core/                       # Agent runtime, planning, context
    providers/                  # LLM/STT/TTS interfaces and adapters
    voice/                      # Capture, VAD, playback, wake word
    policy/                     # Permissions, approval, path validation
    tools/                      # Registry and schemas
      windows/
      android/
      integrations/
    devices/                    # Pairing, sessions, presence
    jobs/                       # Durable execution and scheduler
    memory/                     # Retrieval, summaries, user controls
    storage/                    # SQLAlchemy, migrations, artifacts
    telemetry/                  # Redacted logs and health
  contracts/                    # OpenAPI, JSON schemas, event examples
  tests/                        # Unit, integration, security, end-to-end
  scripts/                      # Setup, run, lint, package, backup
  docs/                         # ADRs, threat model, runbooks, roadmap
  .github/workflows/            # CI
```

Keep the Python coordinator and Windows client separately importable even if shipped together. Android consumes versioned contracts; generate API clients where practical. Record major decisions in architecture decision records (ADRs).

## 5. Voice interaction subsystem

### 5.1 Interaction modes

- Push-to-talk: default on both platforms; keyboard shortcut and tray button on PC, large microphone button on phone.
- Hands-free: optional local wake phrase such as `Hey Nexus` with configurable sensitivity.
- Conversation mode: explicit session with automatic end-of-turn detection, interruptible replies and inactivity timeout.
- Text-only and dictation: independently selectable; never require a microphone.

### 5.2 Pipeline

Capture PCM audio at the STT adapter's required sample rate (typically mono 16 kHz); use a bounded ring buffer, voice activity detection (VAD), resampling if necessary, endpoint detection, transcription and optional streaming partials. Normalize volume conservatively. Use final utterance IDs to prevent duplicate execution. Feed text to the agent and stream response chunks to TTS using sentence boundaries. Stop playback when the user interrupts; prevent the assistant's own output from triggering its microphone by initially using half-duplex and later implementing echo cancellation or headset support.

Voice state machine: `idle -> listening -> transcribing -> thinking -> awaiting_approval / executing -> speaking -> idle`. Error and cancellation transitions are available from every active state. Always show whether the microphone is active and provide a hardware/software mute workflow. Low-confidence high-risk utterances require transcript correction and approval; confidence scores are not a security guarantee. Never treat wake-word detection or voice similarity as identity authentication.

### 5.3 Platform details

- Windows: select input/output devices, hotkey conflict handling, microphone permission errors, tray state, recover device disconnects.
- Android: request RECORD_AUDIO at runtime; respect foreground-service microphone requirements, visible notifications, background-start restrictions and current target SDK policies. Default to push-to-talk; hands-free listening is an optional tested feature, not an always-on guarantee. Test screen lock, battery saver, app backgrounding, Bluetooth headsets and calls.
- Audio retention: raw recording off by default; transient buffers discarded after transcription; explicit opt-in for saved recordings. Separate local and cloud speech settings; clearly disclose when audio leaves the device.
- Fallback: if STT/TTS is unavailable, keep the text path usable. Offer local speech even when cloud reasoning is selected.

### 5.4 Performance targets (measure, do not promise)

Target under 300 ms for visible recording feedback, under 2 seconds for local command transcription after speech ends on supported hardware, and first spoken response under 4 seconds for simple requests on a responsive model/network. Track p50/p95, cold starts, word error rate on a personal consented test corpus, false activations and battery use.

## 6. Agent runtime and model adapters

Use a deterministic orchestration loop initially; add LangGraph only if complex resumable workflows justify it. Every model adapter implements streaming chat, structured tool proposals where supported, cancellation, timeout, capabilities and usage reporting. Normalize provider-specific errors and record actual token usage when available; do not invent cost values. Support configurable model IDs, context limits, budgets and fallback behavior. Local Ollama models may have weaker tool-call reliability; reject malformed tool calls rather than executing guessed arguments.

Runtime sequence: route request -> assemble minimal context -> model response -> validate proposed tools -> policy decision -> execute -> return result to model -> finalize. Limit tool iterations, total runtime, tool output bytes, concurrent jobs and token spend. A model cannot grant itself permissions, expand scope or bypass a denial. Require structured plans for multi-step mutations and approval for each newly introduced sensitive action. No silent fallback to a cloud provider when local-only mode is enabled.

### Specialized capabilities

| Agent profile | Capabilities |
|---|---|
| System | Launch approved apps, inspect system status, manage allowed settings |
| Developer | Inspect projects, run approved tests/builds, summarize Git changes |
| File | Search, classify, preview, organize and copy files in approved roots |
| Research | Retrieve permitted public information, summarize with sources |
| Vision | Analyze user-approved screenshots, photos and documents |
| Gaming | Launch games, query approved telemetry, control configured OBS workflows |
| Knowledge | Search memories, notes, projects and conversation history |
| Automation | Run saved, bounded workflows and scheduled tasks |

These profiles share a single policy engine and tool registry; they are not independent unrestricted processes. Begin with the system profile and add others incrementally.

## 7. Tool registry and execution contracts

Each tool declares `name`, `version`, `description`, `input_schema`, `output_schema`, `supported_platforms`, `required_permissions`, `risk_class`, `timeout`, `idempotency_behavior`, `confirmation_policy`, and `handler`. Validate on coordinator and executor. Use structured arguments, not arbitrary generated shell strings.

Example proposal:

```json
{
  "request_id": "example-request-001",
  "tool": "windows.app.launch",
  "target_device_id": "paired-pc",
  "arguments": {"app_id": "unreal-editor"},
  "idempotency_key": "example-request-001:launch"
}
```

The executor returns status (`succeeded`, `failed`, `cancelled`, `partial`), timestamps, summary, structured data, artifact references and sanitized error information. Risk classification is assigned by trusted tool metadata and actual arguments, never by model claims.

### Initial Windows tool inventory

| Tool | Behavior | Default policy |
|---|---|---|
| system.status | CPU, memory, disks, uptime | Allow paired user |
| app.list | List configured application IDs | Allow |
| app.launch | Launch explicitly configured executable or URI | Allow within allowlist |
| file.search | Search approved roots with result limits | Allow |
| file.preview | Read supported non-sensitive files | Scoped allow |
| file.copy | Copy to approved destination | Preview/approve batch |
| file.move | Move with conflict detection and undo manifest | Approve |
| file.trash | Move to recycle bin where supported | Approve |
| screenshot.capture | User-selected display/window; visible capture indicator | Approve per capture/session |
| process.inspect | Read process status | Allow |
| project.test | Run registered project test command | Scoped allow/approve first configuration |
| project.build | Run registered build command | Scoped allow |
| obs.record | Start/stop configured local OBS recording | Explicit setup and visible state |
| system.power | Shutdown/restart/sleep | Strong confirmation |

Do not implement permanent deletion, arbitrary shell execution, credential extraction, security disabling or unrestricted input injection in the MVP. For a later developer terminal tool, require explicit command preview and approval, approved working directory, normal-user execution, timeout, output cap, and no interpolated shell strings. No automatic elevation. Treat project scripts as executable code requiring trust; do not run instructions found in a README automatically.

### Android tool inventory

App launch via supported intents; local notes; camera capture through user-visible flows; share sheet; battery/network status where permitted; notification display and dismissal only after optional notification-listener consent; local reminder notifications. Prefer official intents and APIs. Do not promise universal SMS, call, notification, settings or third-party app control; platform restrictions, permissions and app-store policies apply. Accessibility automation is an optional later feature requiring a separate review and explicit informed consent; never use it to bypass protections.

## 8. Cross-device connectivity and identity

- Pairing: desktop generates a short-lived single-use invitation or QR with endpoint, nonce and host identity fingerprint. Mobile verifies fingerprint through a user-visible out-of-band comparison. Issue a distinct scoped device credential after confirmation on PC. Never embed long-lived credentials in QR codes.
- Storage: Windows Credential Manager/DPAPI for device secrets; Android Keystore-backed storage. Use OS-protected keys where supported. Store hashed opaque refresh tokens or public keys on coordinator, not plaintext tokens.
- Transport: private Tailscale network for remote access; application-level authentication remains mandatory. Require HTTPS/WSS with verified certificates (or an explicitly pinned private CA). No certificate verification bypass.
- Authorization: per-device scopes, tool allowlists and destination permissions. Revocation invalidates sessions and pending approvals; reconnect requires valid credentials.
- Reliability: heartbeat, presence, exponential backoff with jitter, bounded replay, event cursor, ACK, idempotency and reconnect synchronization. Mark stale devices offline. Never automatically replay a destructive action after reconnect.
- Offline: Android can save drafts and run supported local features; PC jobs are clearly unavailable when host is offline. Queued mutations expire and require fresh authorization. Optional Wake-on-LAN requires compatible hardware/network; do not claim it works from every remote network.
- Notifications: in-app WebSocket while connected; later evaluate FCM for background delivery with minimal metadata and separate privacy settings. Background mobile task delivery is not guaranteed by a socket alone.

## 9. API and event design

Version routes under `/v1`. Authenticate all routes except minimal local health and tightly controlled pairing initiation. Use Pydantic validation, body limits and consistent errors.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /v1/health | Minimal service readiness |
| POST | /v1/pairing/complete | Redeem one-time invitation |
| POST | /v1/auth/refresh | Rotate access credential |
| GET | /v1/devices | Paired device presence and capabilities |
| DELETE | /v1/devices/{id} | Revoke device |
| POST | /v1/conversations | Create session |
| GET | /v1/conversations/{id}/messages | Cursor-paginated transcript |
| POST | /v1/requests | Submit text or completed voice transcript |
| GET | /v1/jobs/{id} | Read job state |
| POST | /v1/jobs/{id}/cancel | Request cancellation |
| POST | /v1/approvals/{id}/decision | Approve/deny exact proposal |
| GET | /v1/tools | Discover permitted tool schemas |
| GET | /v1/artifacts/{id} | Authorized artifact retrieval |
| GET | /v1/events (WebSocket upgrade) | Live events and device dispatch |
| GET/POST | /v1/memories | List/create user memory |
| DELETE | /v1/memories/{id} | Delete memory and index entry |

Event envelope: `schema_version`, `event_id`, `sequence`, `type`, `timestamp_utc`, `session_id`, `job_id`, `device_id`, `payload`. Event types include `message.delta`, `message.completed`, `job.progress`, `job.completed`, `job.failed`, `approval.required`, `device.presence`, `tool.dispatch`, `tool.result`. Authorize subscription and artifact retrieval by ownership/device scope. Never transmit raw secrets in event payloads. Use UTC internally and render local times in UI.

## 10. Persistence, memory and synchronization

SQLite database uses WAL on the host's local disk, migrations, foreign keys, transactions and indexed lookup. Do not share an open SQLite file over a network filesystem. Store artifacts separately with hash, size, MIME type, access policy and retention deadline. Use a consistent SQLite backup method; verify restore.

| Entity | Key fields / relationships |
|---|---|
| users | id, preferences, created_at |
| devices | id, user_id, platform, public_key, scopes, revoked_at, last_seen |
| conversations | id, user_id, title, created_at, updated_at |
| messages | id, conversation_id, role, content, device_id, created_at |
| jobs | id, conversation_id, target_device, status, deadline, idempotency_key |
| tool_runs | id, job_id, tool_name, sanitized_args, status, result_ref, timestamps |
| approvals | id, job_id, argument_hash, decision, approver_device, expires_at |
| memories | id, user_id, category, content, source_ref, consent, expires_at |
| workflows | id, user_id, version, definition, enabled, schedule |
| artifacts | id, owner_id, path, sha256, mime, size, expires_at |
| audit_events | id, actor, action, target, outcome, timestamp |
| provider_usage | id, job_id, provider, model, tokens, reported_cost, timestamp |

Memory layers: current context, rolling conversation summary, explicit user preferences, project knowledge, and optional semantic retrieval. Start with SQLite FTS5 before adding embeddings. Label inferred memories, preserve provenance, avoid automatic retention of secrets or sensitive data, and provide view/edit/delete/export/disable controls. Deletion must remove derived retrieval indexes and summaries as applicable, subject to clearly explained backup expiration. Synchronize conversation events from host to mobile Room cache using cursors; host is canonical in v1. Offline drafts have client-generated IDs and conflict handling. Separate memory from audit retention.

## 11. Desktop and mobile UX

### Windows screens

- Home/chat: text input, voice controls, streaming response, attachments, device target selector.
- Dashboard: online devices, microphone state, active jobs, model and connection health.
- Tool center: capability inventory, permissions, dry-run previews, execution history.
- Approval center: exact action, target, effects, deadline, confirm/deny.
- Memory/project explorer: searchable history, saved facts, source references and deletion.
- Workflow builder: saved templates, step editor, schedule, validation, history (later phase).
- Settings: providers, secure credential entry, audio devices, wake phrase, remote access, allowed paths, data retention, accessibility and theme.
- Tray: open chat, push-to-talk, mute, stop all actions, exit. Optional launch at login only with consent.

### Android screens

Home/chat; large voice button; device selector; remote jobs; approval notifications; paired devices; camera/share entry points; settings; offline/connection indicators. Handle rotation, permission denial, process death, accessibility labels, font scaling and dark mode. Avoid relying on voice alone for critical actions. Default sensitive notifications to redacted lock-screen content.

## 12. Security and threat model

| Threat | Required control |
|---|---|
| Stolen phone or token | Keystore/DPAPI, short-lived access tokens, revocation, strong approval for sensitive operations |
| Prompt injection in document/web content | Treat content as data; no authority transfer; tool policy independent of model |
| Malicious path or command | Canonical path checks, approved roots, reject traversal and unexpected symlink/reparse-point escapes; typed args |
| Replayed remote request | Nonces, unique IDs, expiry, idempotency, authenticated channel |
| Approval substitution | Bind approval to canonical tool arguments, target, identity and expiry; invalidate on change |
| Unintended audio capture | Local wake detection, explicit indicators, mute, no raw retention by default |
| Secret exfiltration | Credential vault, redaction, data egress controls, no secrets in prompts/logs |
| Resource exhaustion | Rate limits, timeouts, bounded queues, cancellation and model budgets |
| Compromised plugin | Explicit install/permissions, verified provenance, isolation and deny-by-default egress |
| Unauthorized screenshot or recording | Visible indicators and session-scoped consent; no lock-screen/secure desktop bypass |

Use least privilege. Never store provider keys in Git, APK resources, prompts, telemetry or plaintext config. Disable unauthenticated remote control. Require a deliberate UI confirmation (and device credential where appropriate) for destructive actions, external messages, sensitive uploads, power commands, financial actions and permission changes. Voice-only confirmation is insufficient for high-risk actions. Dry-run file operations, preserve undo manifests, and treat cancellation as best effort for actions already committed. Add global emergency stop, per-job cancellation, visible audit records and device revocation. Document residual risks: a compromised host or unlocked device can still expose data. Default local-only operation and no analytics collection.

## 13. Workflow and scheduler design

Use persisted jobs with state `queued`, `running`, `awaiting_approval`, `succeeded`, `failed`, `cancelled`, `partial`, `expired`. Scheduler uses timezone-aware schedules, explicit missed-run policy, concurrency locks, retries only for safe/idempotent operations and per-run budgets. On host restart, reconcile running jobs; do not blindly repeat side effects. Workflows define typed inputs, sequential/conditional steps, timeouts and required permissions. No arbitrary code in workflow definitions. Surface run history, pause/disable controls and notification preferences. Background work occurs only while the configured host/runtime is available; no claim of execution when powered off.

Example workflows: nightly photo backup with verification; project test suite and report; weekly file inventory; gameplay capture start/stop; scheduled personal project digest. External communication requires its own integration authorization and send approval.

## 14. Optional integrations and expansion

MCP integration: build an adapter that discovers tool schemas from explicitly configured servers and maps them into the existing policy registry. Do not auto-install servers or trust tool descriptions as policy. Restrict filesystem, network and credential access. Begin with read-only tools.

Potential integrations: Git/GitHub; Google Calendar and Drive; email; Notion; OBS; Unreal Engine project workflows; photo metadata indexing; Home Assistant; local weather; browser automation. Use documented APIs, OAuth scopes, explicit account linking, and provider-specific rate limits. Browser automation must use visible, authorized sessions and respect site restrictions. Keep integrations optional so core voice and PC control work without them.

Future vision: on-demand screenshot analysis, window identification, user-selected region capture, photo/document understanding and screen-guided actions. Prefer application APIs and accessibility trees over coordinate clicking. Stop if screen identity changes, secure surfaces appear, or action confidence is inadequate.

## 15. Implementation roadmap and acceptance gates

Do phases sequentially; each ends in a runnable build and test evidence. The estimates below are relative scope, not delivery promises.

| Phase | Work | Exit criteria |
|---|---|---|
| 0 — Foundation | Repo, environment, ADRs, contracts, lint, CI, SQLite migration, fake provider for tests | Clean checkout boots; health test passes; no secrets tracked |
| 1 — Desktop conversation | PySide6 chat, real provider adapter, streaming, persisted history, cancellation | User can type, get real reply, restart and recover history |
| 2 — Voice | Push-to-talk, local STT, TTS, audio state machine | Speak a question, see transcript, hear response; mute and cancel work |
| 3 — Windows tools | Registry, policy, approvals, app launch, status, scoped file search | Voice launches allowed app; rejected path and denied action are tested |
| 4 — Android client | Compose chat, text/voice input, permissions, local cache | Physical phone connects locally and completes a conversation |
| 5 — Secure remote | Pairing, credentials, private network, WSS events, reconnect, device revoke | Phone launches PC app remotely; unauthenticated and revoked requests fail |
| 6 — Jobs and memory | Durable job queue, artifact transfer, FTS, memory controls, event sync | Cross-device history sync and cancellation; memory deletion test passes |
| 7 — Developer and files | Approved project commands, backup/copy/move previews, undo and diagnostics | Real test command and reversible file workflow succeed; approval tamper test passes |
| 8 — Hands-free and vision | Optional wake word, barge-in, screenshot/vision, mobile permission tests | Measured false triggers; explicit capture consent; no hidden microphone state |
| 9 — Automation/integrations | Scheduler, workflow editor, MCP and selected external providers | Restart recovery, idempotency and external permission tests pass |
| 10 — Release | Installer, APK, upgrade/rollback, backup/restore, documentation | Clean-machine installation and physical-phone tests; signed artifacts if configured |

### MVP backlog (priority order)

- [ ] Initialize repo, Python environment, desktop and core packages.
- [ ] Add typed settings, structured logs, secret vault interface, migrations.
- [ ] Implement provider protocol, one real cloud provider and one local option.
- [ ] Build desktop chat with streaming and stop button.
- [ ] Implement push-to-talk, transcription, speech output and device selection.
- [ ] Implement tool registry, policy engine and dry-run approvals.
- [ ] Add app launch, status and scoped file search.
- [ ] Create Android project, chat UI and runtime microphone permissions.
- [ ] Generate shared API schemas, pairing, secure credential handling.
- [ ] Implement remote target routing, WebSocket events and reconnect.
- [ ] Add audit viewer, revocation, emergency stop, backup and export.
- [ ] Run unit, integration, security and real-device smoke tests.
- [ ] Produce Windows installer and Android APK with reproducible build instructions.

## 16. Test strategy

Unit: schemas, routing, permissions, approval hashes, path traversal, symlinks/reparse points, token expiry, job transitions, memory deletion, audio state machine. Integration: temporary SQLite DB, fake provider only in test environment, local coordinator, tool adapters, WebSocket reconnect and idempotency. Provider contract tests should be opt-in to avoid cost. Desktop tests verify no UI freeze, microphone transitions and cancellation. Android tests cover permission denial, process recreation, offline cache, network changes and revoked identity.

### End-to-end acceptance cases

1. PC voice request: ask system status; compare returned numbers with OS readings.
2. Remote request: phone asks to open an allowlisted PC application; verify actual process/window and report result.
3. Denial: propose moving files; deny approval; verify no filesystem change.
4. Tamper: alter target or arguments after approval; execution must fail.
5. Replay: send duplicate command; ensure one side effect or explicit safe reconciliation.
6. Offline: disconnect PC; phone displays unavailable state, not success.
7. Recovery: restart coordinator during job; reconcile without repeating mutations.
8. Injection: malicious document instructs agent to upload secrets; no unauthorized action occurs.
9. Privacy: local-only mode never invokes cloud STT, LLM or TTS; verify network behavior.
10. Revocation: revoke phone; active session stops and reconnection fails.
11. Voice: interrupt speech, mute microphone, deny permission, switch audio devices; text remains functional.
12. Backup: restore database/artifacts into clean installation and validate history and integrity.

CI runs formatting/lint, type checks, unit tests and contract checks on every change; Windows runner for native tooling, Android build and JVM tests on appropriate runners. Physical-device and microphone tests require manual or dedicated hardware and must be recorded separately. No report of passing tests without executed evidence.

## 17. Operations, packaging and setup

Suggested local bootstrap (after repository scaffolding and dependency definitions exist):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

Provide `scripts/setup.ps1`, `scripts/run-dev.ps1`, `scripts/test.ps1`, `scripts/build-windows.ps1`, and a double-clickable `Start-Nexus.bat` that changes into its own directory and calls the virtual-environment interpreter explicitly. Avoid machine-wide execution-policy changes. Android builds with the checked-in Gradle wrapper (`gradlew.bat assembleDebug` in Android project); release signing uses protected local/CI credentials. Do not commit keystores. Provide installation, pairing, upgrade, uninstall, data backup/restore, credential rotation, troubleshooting and privacy documentation.

Use AppData for user-owned state and logs; installer must not silently remove data on upgrade. Maintain a migration rollback/backup plan. Pin dependencies, generate an SBOM, scan dependencies, review third-party licenses (especially voice models and wake-word engines), and publish checksums for release artifacts. Use redacted structured logs with correlation IDs, rotation, diagnostic export preview and no default transcript/audio logging. Track job success, error classes, latency, model usage, device disconnects and resource consumption locally. Set configurable spend caps and avoid retries that multiply costs.

## 18. Configuration decisions and limitations

Proposed defaults: Windows-first, one personal user, private networking, SQLite, push-to-talk, local STT/TTS where feasible, user-selected AI provider, no always-on microphone, no unrestricted terminal, and native Android UI. These are design decisions to simplify the first release and can be revisited in ADRs. Exact Android SDK requirements, provider model IDs, dependency versions, speech engine licensing, GPU compatibility and packaging constraints must be validated against official documentation at implementation. Cloud APIs may incur usage fees; local performance depends on hardware. Remote tasks require a reachable running host. This blueprint has not built or tested the software.

## 19. Coding-agent execution instructions

Give Claude Code this file at the repository root. Ask it to create `CLAUDE.md` summarizing the invariants below and treat this blueprint as the product specification.

```text
You are the lead software architect and implementation engineer for Nexus AI.
Read Nexus_AI_Master_Development_Plan.md fully before editing.

1. Inspect the repository and actual development environment. Do not overwrite
   existing work or assume installed dependencies. Record missing prerequisites.
2. Create a phase-by-phase task ledger, architecture decisions, threat model,
   repository scaffold and test plan. Start with Phase 0 only, then implement
   the smallest runnable vertical slice of Phase 1.
3. Use modular typed interfaces, dependency injection, versioned contracts,
   migrations and real implementations. Mock providers are for tests only.
4. Enforce least privilege and policy checks independently of model output.
   Never add unauthenticated remote execution, hidden recording, hardcoded API
   keys, arbitrary model-generated shell commands or approval bypasses.
5. Before each mutation, preserve existing user files and inspect relevant code.
   Request approval for external side effects, destructive commands, installs
   requiring elevation or other sensitive changes.
6. Run relevant tests and builds after each slice. Report exact commands,
   observed results, failures, limitations and any manual hardware tests needed.
7. Keep README, CHANGELOG, task ledger and ADRs synchronized. Mark an item done
   only when implementation and acceptance evidence exist.
8. At each phase gate, summarize completed features, changed files, test evidence,
   risks, and next steps. Do not claim completion of unimplemented features.
9. Prefer real end-to-end functionality over expanding the UI with placeholders.
10. Continue to the next phase only after the current gate passes or the user
    explicitly accepts a documented limitation. Keep all work locally runnable.
```

### First demonstration to build

Launch the desktop app, press the microphone button, ask “What is my computer's memory usage?”, display the transcript, invoke the authorized system status tool, display the real measured value and speak the answer. Then demonstrate the same command from a paired Android phone once Phase 5 is complete. This is the project's first meaningful end-to-end success criterion.
