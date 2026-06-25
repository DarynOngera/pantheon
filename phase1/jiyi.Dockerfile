# Build context is the phase1/ directory.
# jiyi-src/ must exist (cloned by setup.sh).
#
# If this exact image tag is unavailable, check:
#   https://hub.docker.com/r/hexpm/elixir/tags
# and set ARG ELIXIR_IMAGE accordingly.

ARG ELIXIR_IMAGE=hexpm/elixir:1.19.5-erlang-28.0.4-debian-bookworm-20260623-slim

FROM ${ELIXIR_IMAGE}

# Build tools needed by EXLA (downloads pre-compiled XLA binaries)
# and for any native NIF dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    build-essential \
    curl \
    ca-certificates \
    libssl3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install hex + rebar
RUN mix local.hex --force && mix local.rebar --force

# ── Layer: dependencies ───────────────────────────────────────────────────────
# Copy only lock files first so Docker caches this layer.
# Rebuilding Jiyi source won't re-download deps unless mix.lock changes.
COPY jiyi-src/mix.exs jiyi-src/mix.lock ./
ENV HEX_HTTP_TIMEOUT=120
RUN for i in 1 2 3; do \
      echo "[deps.get] attempt $i..." && \
      MIX_ENV=dev mix deps.get && break; \
      sleep 5; \
    done

# ── Layer: compile ─────────────────────────────────────────────────────────────
COPY jiyi-src/ .
RUN MIX_ENV=dev mix compile

# ── Entrypoint ─────────────────────────────────────────────────────────────────
COPY jiyi.entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 4000 4001

ENTRYPOINT ["/entrypoint.sh"]
