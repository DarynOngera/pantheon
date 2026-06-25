# PEOS API Reference — Jiyi HTTP Endpoints

Base URL: `http://localhost:4000`

All endpoints except `/mcp` require `Authorization: Bearer <token>`.

Tokens:

- **Shared admin token** — set via `JIYI_API_TOKEN`; full access.
- **Per-agent API key** — created via `POST /admin/agents`; bound to one `agent_id`; capped at `agent_derived` trust tier.
- **MCP session token** — issued via `POST /auth/mcp-token`; short-lived (5 min); used by MCP tool calls.

## Pantheon TUI usage

Pantheon calls these endpoints on your behalf:

- `POST /admin/agents` to onboard a new agent and obtain a per-agent API key.
- `POST /memory/write` when you manually add a fact or when the model emits a `memory_write` tool call.
- `POST /context/assemble` at the start of every chat turn to retrieve ranked memory.

Pantheon stores agent keys and session metadata in `~/.config/peos/store.json`. It passes the per-agent API key to `memory_write` and `context/assemble`, and the shared `JIYI_API_TOKEN` to `admin/agents`.

---

## Memory

### `POST /memory/write`

Write episodic, semantic, or working memory.

**Request headers:**

```http
Authorization: Bearer <token>
Content-Type: application/json
```

**Request body:**

```json
{
  "type": "semantic",
  "agent_id": "agent-1",
  "session_id": "session-1",
  "org_id": "org-1",
  "content": {
    "subject": "project",
    "predicate": "uses",
    "object": "Elixir"
  },
  "provenance": {
    "source": "user_message",
    "ingestion_method": "direct_write",
    "trust_tier": "human_asserted"
  },
  "scope": "session_shared"
}
```

Fields:

| Field | Required | Description |
|-------|----------|-------------|
| `type` | yes | `episodic`, `semantic`, or `working` |
| `agent_id` | yes | Owning agent |
| `content` | yes | Memory payload; shape depends on `type` |
| `provenance` | yes | Object with `source`, `ingestion_method`, `trust_tier` |
| `scope` | yes | `agent_private`, `session_shared`, or `org_shared` |
| `session_id` | no | Required for `session_shared` scope |
| `org_id` | no | Required for `org_shared` scope |

**Responses:**

- `200` — memory written: `{"status": "written", "id": "..."}`
- `200` — anomaly detected, quarantined: `{"status": "quarantined", "id": "..."}`
- `200` — duplicate detected: `{"status": "duplicate", "id": "..."}`
- `400` — validation or write error
- `401` — missing or invalid token
- `403` — agent_id mismatch

### `POST /context/assemble`

Rank and retrieve relevant memory for a task.

**Request body:**

```json
{
  "agent_id": "agent-1",
  "session_id": "session-1",
  "org_id": "org-1",
  "task": "What does the project use?",
  "token_budget": 4000,
  "memory_scopes": ["agent_private", "session_shared", "org_shared"]
}
```

Fields:

| Field | Required | Default |
|-------|----------|---------|
| `agent_id` | yes | — |
| `session_id` | yes | — |
| `task` | yes | — |
| `org_id` | no | `null` |
| `token_budget` | no | `4000` |
| `memory_scopes` | no | `["agent_private", "session_shared", "org_shared"]` |

**Response:** `200` with ranked context object.

---

## Authentication

### `POST /auth/mcp-token`

Issue a short-lived MCP session token.

**Request body:**

```json
{
  "agent_id": "agent-1",
  "org_id": "org-1"
}
```

**Response:**

```json
{
  "token": "...",
  "expires_in": 300
}
```

---

## Admin

All `/admin/*` endpoints require the shared admin token.

### `POST /admin/agents`

Create a per-agent API key.

**Request body:**

```json
{
  "agent_id": "agent-1",
  "org_id": "org-1"
}
```

**Response:** `201`

```json
{
  "agent_id": "agent-1",
  "api_key": "..."
}
```

### `GET /admin/quarantine`

List pending quarantine entries.

**Response:** `200`

```json
{
  "entries": [
    {
      "id": "...",
      "target_table": "semantic",
      "reason": "...",
      "created_at": "...",
      "payload": {}
    }
  ]
}
```

### `POST /admin/quarantine/:id/promote`

Promote a quarantined entry into live memory.

**Response:** `200` `{"status": "promoted", "id": "..."}`

### `POST /admin/quarantine/:id/reject`

Reject and delete a quarantined entry.

**Response:** `200` `{"status": "rejected", "id": "..."}`

---

## MCP

### `POST /mcp`

Streamable HTTP MCP endpoint. Used by MCP clients when `JIYI_MCP_TRANSPORT=streamable_http`.

Bearer auth is **not** required at the router; MCP tool calls authenticate per-call via `session_token` inside the tool arguments.

---

## Trust tiers

| Tier | Who can claim | Use |
|------|---------------|-----|
| `human_asserted` | shared admin token only | Highest trust |
| `agent_derived` | per-agent keys, MCP session tokens | Normal agent output |
| `external_untrusted` | any token | Always routed to quarantine |

## Memory scopes

Visibility is derived from the caller's identity at query time:

| Scope | Visible when |
|-------|--------------|
| `agent_private` | `agent_id` matches |
| `session_shared` | `session_id` matches |
| `org_shared` | `org_id` matches |

## Examples

```bash
JIYI_API_TOKEN=$(grep '^JIYI_API_TOKEN=' phase1/.env | cut -d= -f2)

# Write memory
curl -s -X POST http://localhost:4000/memory/write \
  -H "Authorization: Bearer $JIYI_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "semantic",
    "agent_id": "pantheon",
    "content": {"subject": "PEOS", "predicate": "phase", "object": "1"},
    "provenance": {"source": "setup", "ingestion_method": "direct_write", "trust_tier": "human_asserted"},
    "scope": "agent_private"
  }'

# Assemble context
curl -s -X POST http://localhost:4000/context/assemble \
  -H "Authorization: Bearer $JIYI_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "pantheon", "session_id": "s1", "task": "What phase is PEOS in?"}'
```
