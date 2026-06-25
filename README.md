# PEOS — Personal Engineering Operating System

This project transforms my personal ThinkPad development machine into a **Personal Engineering Operating System (PEOS)**.

It is not a chatbot and it is not just a [Jiyi](https://github.com/DarynOngera/jiyi) proof-of-concept. PEOS is a continuously improving engineering environment that accumulates knowledge, remembers work, assists with decision-making, and reduces context switching.

The system combines:

- **Jiyi** — durable context and memory layer
- **Pantheon** — personal engineering agent interface (custom TUI)
- **Local AI models** — reasoning and embeddings without cloud dependency
- **Development telemetry** — git, shell, WakaTime
- **Knowledge management** — long-term memory, summaries, and insight extraction

The goal is a workstation that can answer:

- What am I working on?
- What did I work on yesterday?
- What did I learn this month?
- What problems have I solved before?
- What should I focus on next?
- What context is relevant right now?
- What project knowledge already exists?

without manually searching notes, chats, repositories, or browser history.

---

## Core design principles

1. **Local first** — store, process, and embed data locally. Cloud services may be used for advanced reasoning but are not required for core functionality.
2. **Progressive enhancement** — each phase delivers a complete, usable feature. No phase exists only to support a future phase.
3. **Context compounds** — the system becomes more useful over time as memories, activity, and relationships accumulate.
4. **Agent-centric** — Pantheon is the primary interface. Jiyi provides context; Pantheon provides action.

---

## Project layout

```
~/peos/
├── README.md              # this file
├── API.md                 # Jiyi HTTP API reference + Pantheon TUI notes
├── run.sh                 # launch the Pantheon TUI
├── requirements.txt       # Python dependencies for Pantheon
├── peos/                  # Pantheon TUI source
│   ├── tui/
│   │   ├── app.py
│   │   └── screens/
│   ├── jiyi.py            # Jiyi HTTP client
│   ├── ollama.py          # Ollama client
│   └── config.py          # local state/config helpers
└── phase1/                # Docker-local AI foundation
    ├── docker-compose.yml
    ├── jiyi.Dockerfile
    ├── jiyi.entrypoint.sh
    ├── setup.sh
    ├── benchmark.py
    ├── .env               # created by setup.sh; contains secrets
    └── embed-adapter/
```

---

## Docker quick start (Phase 1)

Phase 1 enables local inference by deploying Jiyi, Ollama, Postgres, and a small embedding adapter inside Docker.

```bash
cd ~/peos/phase1

# 1. Generate a Jiyi API token
openssl rand -hex 32

# 2. Create and edit .env (paste the token, set a DB password)
cp .env.example .env
# edit .env: JIYI_DB_PASSWORD, JIYI_API_TOKEN

# 3. Build and start everything (first run: 10–30 min for EXLA + model pulls)
./setup.sh

# 4. Verify
python3 benchmark.py

# 5. Test Jiyi (will return 404, but proves the server is up)
curl -s http://localhost:4000/
```

After the first run, use `docker compose up -d` to start and `docker compose down` to stop.

### Day-to-day commands

```bash
docker compose up -d          # start everything
docker compose down           # stop everything (data preserved)
docker compose logs -f jiyi   # watch Jiyi logs
docker compose logs -f ollama # watch Ollama logs
docker compose ps             # check service health
```

### Phase 1 configuration

Set these in `phase1/.env`:

| Variable | Purpose |
|----------|---------|
| `JIYI_DB_USER` | Postgres username |
| `JIYI_DB_PASSWORD` | Postgres password |
| `JIYI_API_TOKEN` | Shared admin bearer token for Jiyi HTTP API |
| `REASONING_MODEL` | Ollama reasoning model, e.g. `qwen2.5:7b` |
| `EMBED_MODEL` | Ollama embedding model, e.g. `nomic-embed-text` |

### Ports

| Service | Host port | Container port |
|---------|-----------|----------------|
| Jiyi HTTP | 4000 | 4000 |
| Jiyi MCP | 4001 | 4001 |
| Ollama | 11434 | 11434 |

The embed adapter is not exposed to the host; it is reachable only inside the Docker network at `http://embed-adapter:11435`.

---

## Pantheon TUI

Pantheon is the custom Textual interface for PEOS. It wraps the Jiyi memory service and Ollama so you can onboard agents, create sessions, chat with memory-aware context, and write facts without hand-crafting HTTP calls.

### Run Pantheon

```bash
cd ~/peos
./run.sh
```

First time only:

```bash
cd ~/peos
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### What you can do

- **Agents** — create per-agent API keys bound to an `agent_id`
- **Sessions** — create and switch conversation contexts
- **Chat** — select an Ollama model, send a message; Pantheon calls `context/assemble` first, then Ollama `/api/chat` with a `memory_write` tool
- **Facts** — manually write semantic, episodic, or working memories
- **Status** — health-check Jiyi, Ollama, and the embed adapter

State is stored in plain JSON under `~/.config/peos/`.

---

## Roadmap

| Phase | Goal | Feature delivered |
|-------|------|-------------------|
| **1** | Local AI foundation | Local reasoning and embedding via Ollama |
| **2** | Pantheon local intelligence | Memory-aware TUI assistant |
| **3** | Jiyi memory integration | Memory-aware agent |
| **4** | Git activity collection | Project history tracking |
| **5** | Shell activity collection | Command history intelligence |
| **6** | WakaTime integration | Coding effort and time awareness |
| **7** | Daily summaries | Automated engineering briefs |
| **8** | Knowledge consolidation | Long-term memory and insight extraction |
| **9** | Task intelligence | Project and next-action awareness |
| **10** | Personal Engineering Operating System | Unified cognitive layer |

---

## Non-goals

PEOS is not trying to:

- Build another ChatGPT clone.
- Build a general-purpose autonomous agent.
- Build massive AI infrastructure.
- Collect unnecessary personal data.
- Replace normal development workflows.

The objective is to augment engineering work through context accumulation and intelligent retrieval.

---

## API reference

See [API.md](API.md) for the Jiyi HTTP endpoints used in Phase 1.
