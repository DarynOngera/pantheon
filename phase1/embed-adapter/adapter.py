#!/usr/bin/env python3
"""
PEOS Embedding Adapter
Translates between Jiyi's embedding protocol and Ollama's API.

Jiyi sends:     POST /embed   {"text": "..."}
Ollama expects: POST /api/embeddings  {"model": "...", "prompt": "..."}
Ollama returns: {"embedding": [...]}  ← already what Jiyi expects

GET /health → 200  (for Docker healthcheck)

stdlib only — no pip installs.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT        = int(os.environ.get("OLLAMA_EMBED_PORT", 11435))
MODEL       = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")
OLLAMA_BASE = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
ENDPOINT    = f"{OLLAMA_BASE}/api/embeddings"


class Handler(BaseHTTPRequestHandler):

    # ── GET /health ───────────────────────────────────────────────────────────

    def do_GET(self):
        if self.path == "/health":
            self._respond(200, {"status": "ok", "model": MODEL})
        else:
            self._respond(404, {"error": "not found"})

    # ── POST /embed ───────────────────────────────────────────────────────────

    def do_POST(self):
        if self.path != "/embed":
            self._respond(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body   = json.loads(self.rfile.read(length))
            text   = body.get("text", "")

            if not isinstance(text, str) or not text.strip():
                self._respond(400, {"error": "missing or empty 'text' field"})
                return

            payload = json.dumps({"model": MODEL, "prompt": text}).encode()
            req     = urllib.request.Request(
                ENDPOINT,
                data=payload,
                headers={"Content-Type": "application/json"},
            )

            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())

            # Ollama returns {"embedding": [...]} — pass straight through.
            # Jiyi accepts {"embedding": [...]} or bare [...].
            self._respond(200, data)

        except urllib.error.HTTPError as exc:
            self._respond(502, {"error": f"ollama http error: {exc.code}"})
        except urllib.error.URLError as exc:
            self._respond(502, {"error": f"ollama unreachable: {exc.reason}"})
        except json.JSONDecodeError:
            self._respond(400, {"error": "invalid JSON in request body"})
        except Exception as exc:  # noqa: BLE001
            self._respond(500, {"error": str(exc)})

    # ── helpers ───────────────────────────────────────────────────────────────

    def _respond(self, status: int, body: dict) -> None:
        encoded = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *_):
        pass  # suppress per-request stdout clutter


def main() -> None:
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(
        f"[embed-adapter] :{PORT}/embed  →  {ENDPOINT}  (model={MODEL})",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
