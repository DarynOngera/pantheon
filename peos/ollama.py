"""HTTP client for the Ollama local inference API."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class OllamaError(Exception):
    pass


@dataclass
class OllamaMessage:
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None = None

    def to_dict(self) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = self.tool_calls
        return msg


@dataclass
class OllamaResponse:
    content: str
    tool_calls: list[dict[str, Any]]
    done: bool
    total_duration_ns: int | None = None


class OllamaClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            body = exc.read()
            try:
                detail = json.loads(body)
            except json.JSONDecodeError:
                detail = body.decode("utf-8", errors="ignore")
            raise OllamaError(f"HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise OllamaError(f"Request failed: {exc.reason}") from exc

    def list_models(self) -> list[str]:
        result = self._post("/api/tags", {})
        return [m.get("name", "") for m in result.get("models", [])]

    def chat(
        self,
        model: str,
        messages: list[OllamaMessage],
        tools: list[dict[str, Any]] | None = None,
        system: str | None = None,
    ) -> OllamaResponse:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [m.to_dict() for m in messages],
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        if system:
            payload["system"] = system

        result = self._post("/api/chat", payload)
        message = result.get("message", {})
        return OllamaResponse(
            content=message.get("content", ""),
            tool_calls=message.get("tool_calls", []),
            done=result.get("done", False),
            total_duration_ns=result.get("total_duration"),
        )

    def generate(
        self,
        model: str,
        prompt: str,
        system: str | None = None,
    ) -> str:
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system
        result = self._post("/api/generate", payload)
        return result.get("response", "")
