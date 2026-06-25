"""HTTP client for the Jiyi memory service."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class JiyiError(Exception):
    pass


class JiyiClient:
    def __init__(self, base_url: str, api_token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        token: str | None = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        auth_token = token or self.api_token
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"

        data = json.dumps(payload).encode("utf-8") if payload else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
                if not body:
                    return {}
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            body = exc.read()
            try:
                detail = json.loads(body)
            except json.JSONDecodeError:
                detail = body.decode("utf-8", errors="ignore")
            raise JiyiError(f"HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise JiyiError(f"Request failed: {exc.reason}") from exc

    def ping(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/", timeout=5) as resp:
                _ = resp.read()
            return True
        except urllib.error.HTTPError as exc:
            # Any HTTP response means the server is reachable.
            return exc.code < 500
        except Exception:
            return False

    def health(self) -> dict[str, Any]:
        """Deprecated helper; Jiyi currently has no dedicated /health endpoint."""
        if self.ping():
            return {"status": "reachable"}
        raise JiyiError("Jiyi unreachable")

    def create_agent_key(self, agent_id: str, org_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"agent_id": agent_id}
        if org_id:
            payload["org_id"] = org_id
        return self._request("POST", "/admin/agents", payload)

    def write_memory(
        self,
        token: str,
        memory_type: str,
        agent_id: str,
        content: dict[str, Any],
        provenance: dict[str, str],
        scope: str,
        session_id: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": memory_type,
            "agent_id": agent_id,
            "content": content,
            "provenance": provenance,
            "scope": scope,
        }
        if session_id:
            payload["session_id"] = session_id
        if org_id:
            payload["org_id"] = org_id
        return self._request("POST", "/memory/write", payload, token=token)

    def assemble_context(
        self,
        token: str,
        agent_id: str,
        session_id: str,
        task: str,
        org_id: str | None = None,
        token_budget: int = 4000,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "agent_id": agent_id,
            "session_id": session_id,
            "task": task,
            "token_budget": token_budget,
            "memory_scopes": scopes or ["agent_private", "session_shared", "org_shared"],
        }
        if org_id:
            payload["org_id"] = org_id
        return self._request("POST", "/context/assemble", payload, token=token)

    def list_quarantine(self) -> list[dict[str, Any]]:
        result = self._request("GET", "/admin/quarantine")
        return result.get("entries", [])

    def promote_quarantine(self, entry_id: str) -> dict[str, Any]:
        return self._request("POST", f"/admin/quarantine/{entry_id}/promote", {})

    def reject_quarantine(self, entry_id: str) -> dict[str, Any]:
        return self._request("POST", f"/admin/quarantine/{entry_id}/reject", {})
