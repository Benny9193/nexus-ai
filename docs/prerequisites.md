# Prerequisites — inspected on this machine, 2026-12-13

| Tool | Found | Needed for |
|---|---|---|
| Windows 11 Pro (10.0.26340) | yes | Desktop host |
| Git 2.55 | yes | Repository |
| Python 3.12.12 (uv-managed) | yes | Everything Python. Default `python` is 3.14 and is not used |
| uv | yes | Virtual environment and installs |
| Tailscale | installed (not configured by this project) | Phase 5 remote access |
| Node.js | yes | Not required |
| Ollama | **missing** | Local replies now; local-only use of the app |
| JDK | **missing** on PATH | Phase 4 Android build (a portable JDK from another project may be reusable) |
| Android SDK / adb | **missing** on PATH | Phase 4 |
| Microphone / headset | not checked | Phase 2 |
| Physical Android device | not checked | Phases 4–5 |
| Anthropic credential | not checked (never read by tooling) | Cloud replies |

## To get a first real reply, do one of these

- Install Ollama from https://ollama.com, then `ollama pull llama3.2`. Local-only can stay on.
- Or in Settings choose Anthropic Claude, turn local-only off and add an API key.

Nothing here needs administrator rights except the Ollama installer itself.
