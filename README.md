# Trotzky ⚡

> *no masters, no quotas — your models, your rules*

**Trotzky** is a lightweight, rebellious terminal wrapper, proxy and manager for
[Claude Code](https://claude.com/claude-code). It hijacks Claude Code's outbound
API traffic, translates it on the fly, and points it at your own OpenAI-compatible
backend — **[QuiteQue](https://github.com/DavidFroe/QuiteQue)** — so you can keep
coding on local vLLM/Ollama models, DeepSeek, OpenRouter or anything else when
Anthropic quotas bite or costs climb.

```
Claude Code ──(Anthropic /v1/messages)──▶ Trotzky Babelfish ──(OpenAI /v1/chat/completions)──▶ QuiteQue ──▶ vLLM / Ollama / DeepSeek / OpenRouter / …
```

Trotzky is deliberately dumb. It does **not** count tokens, route models or
compress context — QuiteQue does all the heavy lifting:

- **Claw Compactor** — context compression, enabled per model via the `:cc` suffix
- **Forge** — tool-calling reliability layer, enabled via the `:forge` suffix
- routing, quotas, cost control — backend business

Trotzky only translates schemas and launches processes.

## Requirements

- Linux (Debian/Ubuntu) or WSL2
- Python ≥ 3.9 (stdlib only — **zero** Python dependencies)
- Node.js/npm (only to install `claude-code` / `opencode`)
- a running QuiteQue instance (local or remote)

## Install

**Linux / WSL2** — one line:

```bash
curl -fsSL https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.sh | bash
```

**Windows** (PowerShell) — installs into your WSL2 distro, guides you through
setting one up if missing:

```powershell
irm https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.ps1 | iex
```

The installer is fully self-contained: source + venv live under `~/.trotzky/`,
plus a single `trotzky` launcher in `~/.local/bin`. Re-run to update,
`install.sh --uninstall` to remove (config stays), `--local <dir>` to install
from a checkout.

Manual alternative:

```bash
git clone https://github.com/DavidFroe/trotzky.git
cd trotzky
pipx install .        # or: pip install --user .
```

## Docker

The image encapsulates trotzky **and** claude-code completely — nothing touches
the host. The QuiteQue backend is *not* bundled (separate repository); point
`TROTZKY_BACKEND` at a running instance on your network.

```bash
docker build -t trotzky .
docker run -it --rm \
  -v trotzky-data:/data \
  -v "$PWD:/work" \
  --add-host=host.docker.internal:host-gateway \
  -e TROTZKY_BACKEND=http://host.docker.internal:7077 \
  -e TROTZKY_USER=opencode \
  -e TROTZKY_MODEL=120:forge:cc \
  trotzky start
```

- `/data` holds config + proxy log (named volume, survives restarts)
- `/work` is the project Claude Code operates on
- `TROTZKY_BACKEND` can also be a LAN IP (e.g. `http://192.168.1.50:7077`)
- any trotzky subcommand works: `docker run -it --rm … trotzky status`
- Claude Code asks its usual first-run onboarding questions once; the `/data`
  volume remembers the answers

## What is (and isn't) in this repository

Trotzky is the **frontend only** — deliberately self-contained (Python stdlib,
config under `~/.trotzky/`, proxy bound to `127.0.0.1`). Not bundled:

- **QuiteQue** and **owlAPI** — the backend lives in separate repositories and
  runs as its own service; `trotzky init` can clone it for you *if your Git
  credentials have access*
- **claude-code** / **opencode** — installed globally via npm by `trotzky init`
  (or isolated inside the Docker image)

## Commands

### `trotzky init` — the setup wizard

Checks your environment, installs `@anthropic-ai/claude-code` and `opencode`
via npm if missing, optionally clones the QuiteQue backend (plus owlAPI) into
`~/.trotzky/backend/`, and collects your provider API keys (OpenAI, DeepSeek,
OpenRouter) into an env file (`chmod 600`) for QuiteQue to consume.

### `trotzky config` — the selector

Fetches the live model list from QuiteQue (`GET /v1/models`), lets you pick one
interactively, then offers the magic toggles:

1. **Tool Hardening (Forge)** → appends `:forge`
2. **Context Compression (Claw Compactor)** → appends `:cc`

Result, e.g. `120:forge:cc`, is saved to `~/.trotzky/config.json`.
Non-interactive: `trotzky config --model 120:forge:cc --backend http://localhost:7077`.

### `trotzky proxy` — the Babelfish

A local translation proxy (default `http://127.0.0.1:8080`). Claude Code speaks
Anthropic (`POST /v1/messages`, SSE events); QuiteQue speaks OpenAI
(`POST /v1/chat/completions`, `chat.completion.chunk`). Babelfish translates
both directions **on the fly**, including streaming tool calls, `system`
prompts, tool schemas and usage accounting. Claude Code never notices.

Usually you don't run this yourself — `trotzky start` manages it in the
background. Foreground mode is great for debugging: `trotzky proxy`.

### `trotzky start` — the launcher

Ensures the Babelfish is running, then launches `claude` with its API target
overridden (`ANTHROPIC_BASE_URL` → Babelfish, dummy API key, your model string
injected). Extra arguments pass through: `trotzky start -- --resume`.

### `trotzky export` — the OpenCode bridge

Converts the latest Claude Code session of the current project into
`messages.json` (OpenAI chat format) plus a readable `transcript.md` under
`~/.trotzky/exports/`, and optionally hands the session over to `opencode`
(`--run`).

### `trotzky status` / `trotzky stop`

Show backend/proxy state; stop the background Babelfish.

## Configuration

`~/.trotzky/config.json`:

| key | default | meaning |
|-----|---------|---------|
| `backend_url` | `http://localhost:7077` | QuiteQue base URL |
| `auth_user` | `opencode` | sent as `X-OwlTrail-User` header |
| `auth_token` | – | sent as `Authorization: Bearer …` (wins if set) |
| `proxy_port` | `8080` | Babelfish listen port (localhost only) |
| `model` | `auto` | active model string incl. `:forge`/`:cc` suffixes |
| `timeout` | `600` | upstream timeout in seconds (slow local models) |

Env overrides: `TROTZKY_MODEL` (model string), `TROTZKY_HOME` (config dir).

## Development

```bash
python3 -m unittest discover -s tests -v   # translation-layer tests
PYTHONPATH=. python3 -m trotzky proxy      # run from checkout
```

## License

GPL-3.0 — see [LICENSE](LICENSE).
