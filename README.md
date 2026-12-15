# Nexus AI

A personal, voice-first AI operating layer for a Windows PC and an Android phone.
Specification: [Nexus_AI_Master_Development_Plan.md](Nexus_AI_Master_Development_Plan.md).

## What works today

Phase 0 (foundation) and the first slice of Phase 1 (desktop conversation):

- Desktop chat window: type a message, watch the reply stream in, **Stop** to cancel.
- History is saved in SQLite and is there after a restart.
- Two model providers: **Ollama** (local) and **Anthropic Claude** (cloud).
- **Local-only mode is on by default.** Nothing is sent to a cloud service until you turn it off.
- API keys are stored in Windows Credential Manager.
- A loopback coordinator API with one route, `GET /v1/health`.

Not built yet: voice, tools (the assistant cannot act on the PC), Android, pairing/remote
access, memory, workflows. See [docs/task-ledger.md](docs/task-ledger.md) for exact status.

## Requirements

- Windows 11 x64, Python 3.12 (`py -3.12` or `uv`), Git.
- For replies, one of:
  - [Ollama](https://ollama.com) installed and running, with a model pulled
    (`ollama pull llama3.2`), or
  - an Anthropic API key (usage is billed by Anthropic, separately from any Claude subscription).

Details and what is still missing on this machine: [docs/prerequisites.md](docs/prerequisites.md).

## Set up and run

```powershell
scripts\setup.ps1
```

If you move or rename the repository folder, run `scripts\setup.ps1` again. The editable install
stores absolute paths, and the desktop tests fail with `No module named 'nexus_desktop'` until it
is reinstalled.

```powershell
scripts\run-dev.ps1
```

Or double-click `Start-Nexus.bat`.

### Choose a provider

Open **Settings** in the app.

- **Ollama:** keep local-only on. Set the model name to one you have pulled.
- **Claude:** select *Anthropic Claude (cloud)*, turn **local-only off**, paste your API key and
  save. Alternatively leave the key empty and sign in once with `ant auth login` in a terminal.
  The default model is `claude-opus-5-5`; change it in Settings if you prefer another.

The status bar always shows the active provider, model and whether cloud use is allowed.

## Test

```powershell
scripts\test.ps1
```

Runs ruff, the format check, mypy and pytest. Tests use transport-level fakes and an offscreen
Qt platform: no network, no microphone and no API cost.

## Where your data lives

| What | Location |
|---|---|
| Conversations | `%LOCALAPPDATA%\NexusAI\nexus.db` |
| Preferences (no secrets) | `%LOCALAPPDATA%\NexusAI\preferences.json` |
| Logs (no message text) | `%LOCALAPPDATA%\NexusAI\logs\nexus.log` |
| API key | Windows Credential Manager, service `NexusAI` |

Set `NEXUS_DATA_DIR` to use a different folder. To back up, close the app and copy the folder.

## Troubleshooting

- **"Ollama is not reachable"** — start Ollama, or pick another provider in Settings.
- **"Local-only mode is on, so 'anthropic' was not contacted"** — turn local-only off in Settings.
- **"No Anthropic credential found"** — add a key in Settings or run `ant auth login`.
- **The window does not open from `Start-Nexus.bat`** — run `scripts\run-dev.ps1` to see the error.

## Project layout

See [CLAUDE.md](CLAUDE.md) for the layout, commands and the invariants every change must keep.
