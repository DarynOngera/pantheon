#!/bin/sh
# Jiyi container entrypoint.
# Postgres is guaranteed healthy by docker-compose depends_on,
# so we can go straight to ecto operations.

set -e

echo "[jiyi] Creating database (idempotent)..."
MIX_ENV=dev mix ecto.create --quiet 2>/dev/null || true

echo "[jiyi] Running migrations..."
MIX_ENV=dev mix ecto.migrate --quiet

echo "[jiyi] Starting Jiyi on :${JIYI_HTTP_PORT:-4000}..."
MIX_ENV=dev exec mix run --no-halt
