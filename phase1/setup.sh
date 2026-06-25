#!/usr/bin/env bash
# PEOS Phase 1 — First-time setup
# Run once. After this, use: docker compose up -d

set -euo pipefail

JIYI_REPO="https://github.com/DarynOngera/jiyi.git"
LOCAL_JIYI="${HOME}/projects/jiyi/jiyi"
MARKER=".models-pulled"

log()  { echo "[setup] $*"; }
die()  { echo "[error] $*" >&2; exit 1; }

# ── 0. Prerequisites check ────────────────────────────────────────────────────

command -v docker   &>/dev/null || die "Docker not found. Install Docker Engine first."
command -v git      &>/dev/null || die "git not found."

docker compose version &>/dev/null || die "Docker Compose v2 not found. Update Docker."

# ── 1. Environment file ───────────────────────────────────────────────────────

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo ""
  echo "  .env created. You must edit it before continuing:"
  echo ""
  echo "    JIYI_DB_PASSWORD  — any secure password"
  echo "    JIYI_API_TOKEN    — run: openssl rand -hex 32"
  echo ""
  echo "  Then re-run this script."
  exit 0
fi

# Basic validation
if grep -qE "^JIYI_DB_PASSWORD=CHANGEME$|^JIYI_API_TOKEN=CHANGEME$" .env; then
  die ".env still has placeholder values. Set JIYI_DB_PASSWORD and JIYI_API_TOKEN."
fi

# ── 2. Clone Jiyi source ──────────────────────────────────────────────────────

if [ -d "$LOCAL_JIYI" ]; then
  log "Using local Jiyi source: $LOCAL_JIYI"
  rm -rf jiyi-src
  mkdir jiyi-src
  rsync -a --exclude=".env" --exclude=".git" --exclude="_build" --exclude="deps" --exclude=".elixir_ls" --exclude=".postman" --exclude="postman" "$LOCAL_JIYI"/ jiyi-src/
elif [ ! -d "jiyi-src" ]; then
  log "Cloning Jiyi..."
  git clone "$JIYI_REPO" jiyi-src
else
  log "jiyi-src present — pulling latest..."
  git -C jiyi-src pull --ff-only
fi

# ── 3. Build and start all containers ────────────────────────────────────────
# First run builds images (Jiyi compile takes a few minutes due to EXLA).

log "Building images and starting containers..."
docker compose up -d --build

# ── 4. Pull Ollama models (one-time, cached in volume) ────────────────────────

if [ -f "$MARKER" ]; then
  log "Models already pulled. Delete $MARKER to force re-pull."
else
  log "Waiting for Ollama to be ready..."
  ATTEMPTS=0
  until docker compose exec ollama curl -sf http://localhost:11434/api/tags &>/dev/null; do
    sleep 3
    ATTEMPTS=$((ATTEMPTS + 1))
    [ $ATTEMPTS -ge 20 ] && die "Ollama did not start after 60s. Check: docker compose logs ollama"
  done

  log "Pulling nomic-embed-text (~274 MB)..."
  docker compose exec ollama ollama pull nomic-embed-text

  # Read reasoning model from .env, default to qwen2.5:7b
  REASONING_MODEL=$(grep '^REASONING_MODEL=' .env | cut -d= -f2 | tr -d ' ' || echo "qwen2.5:7b")
  log "Pulling ${REASONING_MODEL} (~4.7 GB — this will take a while on first run)..."
  docker compose exec ollama ollama pull "$REASONING_MODEL"

  touch "$MARKER"
  log "Models cached in Docker volume 'phase1_ollama_data'."
fi

# ── 5. Wait for Jiyi to be ready ─────────────────────────────────────────────

log "Waiting for Jiyi to finish migrations and start..."
ATTEMPTS=0
until docker compose exec jiyi curl -sf http://localhost:4000 &>/dev/null 2>&1 || \
      docker compose logs --tail=5 jiyi 2>/dev/null | grep -q "Running Jiyi"; do
  sleep 5
  ATTEMPTS=$((ATTEMPTS + 1))
  [ $ATTEMPTS -ge 24 ] && {
    echo ""
    echo "  Jiyi is taking longer than expected."
    echo "  Check progress with: docker compose logs -f jiyi"
    break
  }
done

# ── 6. Smoke test ─────────────────────────────────────────────────────────────

log "Running smoke tests..."

# Ollama reasoning
REPLY=$(docker compose exec ollama \
  curl -s http://localhost:11434/api/generate \
  -d '{"model":"qwen2.5:7b","prompt":"Reply with exactly the word: OK","stream":false}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin).get('response','FAIL').strip())" 2>/dev/null || echo "FAIL")
log "Reasoning model: $REPLY"

# Embed adapter (internal Docker call)
DIM=$(docker compose exec embed-adapter \
  wget -qO- --post-data='{"text":"smoke test"}' \
  --header='Content-Type: application/json' \
  http://localhost:11435/embed \
  | python3 -c "import sys,json; v=json.load(sys.stdin).get('embedding',[]); print(len(v))" 2>/dev/null || echo "0")
log "Embedding adapter: ${DIM}-dim vector"

[ "$DIM" = "768" ] && log "✓ Dimension matches Jiyi default (768)" \
                   || log "⚠ Unexpected dimension: $DIM"

# ── Done ─────────────────────────────────────────────────────────────────────

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Phase 1 complete."
echo ""
echo "  Jiyi HTTP  →  http://localhost:4000"
echo "  Jiyi MCP   →  http://localhost:4001"
echo "  Ollama     →  http://localhost:11434"
echo ""
echo "  Day-to-day:  docker compose up -d"
echo "  Logs:        docker compose logs -f"
echo "  Stop:        docker compose down"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
