#!/usr/bin/env python3
"""
PEOS Phase 1 Benchmark
Run from the host after setup.sh completes.
Calls Ollama and the embed adapter through their exposed/internal ports.

Usage:
    python3 benchmark.py
"""

import json
import time
import urllib.request
from typing import Any

OLLAMA_BASE  = "http://localhost:11434"   # exposed to host
ADAPTER_BASE = "http://localhost:11435"   # change if exposing adapter port

REASONING_MODEL = "qwen2.5:7b"
EMBED_MODEL     = "nomic-embed-text"

BENCH_PROMPTS = [
    "In one sentence: what is a vector database?",
    "Explain the difference between episodic and semantic memory in one sentence.",
    "Write a one-line Elixir function that doubles an integer.",
]

EMBED_TEXTS = [
    "pgvector postgres extension setup",
    "fix segfault in Rust with asan",
    "git rebase interactive squash commits",
    "Elixir GenServer call vs cast",
]


def post(url: str, payload: Any, timeout: int = 120) -> Any:
    data = json.dumps(payload).encode()
    req  = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(url: str, timeout: int = 10) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def hr(title: str = "") -> None:
    print(f"\n{'─' * 56}")
    if title:
        print(f"  {title}")
        print(f"{'─' * 56}")


# ── Integration check ─────────────────────────────────────────────────────────

def check_services() -> bool:
    hr("Service check")
    ok = True

    checks = [
        ("Ollama", f"{OLLAMA_BASE}/api/tags", "GET"),
        ("Embed adapter /health", f"{ADAPTER_BASE}/health", "GET"),
    ]

    for name, url, method in checks:
        try:
            if method == "GET":
                get(url, timeout=5)
            print(f"  ✓  {name}")
        except Exception as exc:
            print(f"  ✗  {name}: {exc}")
            ok = False

    # Model list
    try:
        data  = get(f"{OLLAMA_BASE}/api/tags")
        names = [m["name"] for m in data.get("models", [])]
        for m in [REASONING_MODEL, EMBED_MODEL]:
            hit = next((n for n in names if n.startswith(m.split(":")[0])), None)
            if hit:
                print(f"  ✓  Model: {hit}")
            else:
                print(f"  ✗  Model not pulled: {m}")
                ok = False
    except Exception as exc:
        print(f"  ✗  Could not list models: {exc}")
        ok = False

    return ok


# ── Embedding benchmark ───────────────────────────────────────────────────────

def bench_embed() -> None:
    hr(f"Embedding  →  adapter → Ollama/{EMBED_MODEL}")
    latencies = []
    dim = 0

    for text in EMBED_TEXTS:
        t0   = time.perf_counter()
        resp = post(f"{ADAPTER_BASE}/embed", {"text": text}, timeout=30)
        ms   = (time.perf_counter() - t0) * 1000
        dim  = len(resp.get("embedding", []))
        latencies.append(ms)
        print(f"  {ms:6.0f} ms  dim={dim}  {text!r}")

    avg = sum(latencies) / len(latencies)
    print(f"\n  avg latency : {avg:.0f} ms")
    print(f"  dimension   : {dim}  {'✓ matches Jiyi (768)' if dim == 768 else '⚠ unexpected'}")


# ── Reasoning benchmark ───────────────────────────────────────────────────────

def bench_reasoning() -> None:
    hr(f"Reasoning  →  Ollama/{REASONING_MODEL}")
    tps_list = []

    for prompt in BENCH_PROMPTS:
        t0   = time.perf_counter()
        resp = post(
            f"{OLLAMA_BASE}/api/generate",
            {"model": REASONING_MODEL, "prompt": prompt, "stream": False},
        )
        elapsed = time.perf_counter() - t0

        tokens   = resp.get("eval_count", 0)
        dur_ns   = resp.get("eval_duration", 1)
        tps      = tokens / (dur_ns / 1e9)
        ttft_ms  = resp.get("prompt_eval_duration", 0) / 1e6
        snippet  = resp.get("response", "").strip().replace("\n", " ")[:72]

        tps_list.append(tps)
        print(f"\n  Q: {prompt}")
        print(f"  A: {snippet}")
        print(f"     {tokens} tokens  |  {tps:.1f} t/s  |  TTFT {ttft_ms:.0f} ms  |  {elapsed:.1f}s total")

    avg = sum(tps_list) / len(tps_list)
    print(f"\n  avg tokens/sec : {avg:.1f}")
    print(f"  500-token reply: ~{500/avg:.0f}s at this speed" if avg > 0 else "")

    if avg < 5:
        print(f"\n  ⚠ Below 5 t/s. Consider: ollama pull qwen2.5:3b (1.9 GB, faster)")
    elif avg >= 10:
        print(f"\n  ✓ Good throughput for async PEOS queries.")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("PEOS Phase 1 Benchmark")
    print("i5-8365U · 16 GB RAM · CPU inference")

    if not check_services():
        print("\n  Fix service issues before benchmarking.")
        print("  Check logs:  docker compose logs -f")
        raise SystemExit(1)

    bench_embed()
    bench_reasoning()

    print("\n" + "═" * 56)
    print("  Benchmark complete. Phase 1 verified.")
    print("═" * 56)
