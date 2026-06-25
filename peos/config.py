"""Configuration and state storage for PEOS."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_JIYI_URL = "http://localhost:4000"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_EMBED_ADAPTER_URL = "http://localhost:11435"
DEFAULT_MODEL = "qwen2.5:7b"


def _config_dir() -> Path:
    path = Path.home() / ".config" / "peos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_json(name: str) -> dict[str, Any]:
    path = _config_dir() / name
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_json(name: str, data: dict[str, Any]) -> None:
    path = _config_dir() / name
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _find_env_file() -> Path | None:
    candidates = [
        Path.home() / "peos" / "phase1" / ".env",
        Path.cwd() / "phase1" / ".env",
        Path.home() / "peos" / ".env",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _read_dot_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass
class PeosConfig:
    jiyi_url: str = DEFAULT_JIYI_URL
    ollama_url: str = DEFAULT_OLLAMA_URL
    embed_adapter_url: str = DEFAULT_EMBED_ADAPTER_URL
    jiyi_api_token: str | None = None
    default_model: str = DEFAULT_MODEL

    @classmethod
    def load(cls) -> "PeosConfig":
        raw = _load_json("config.json")
        token = raw.get("jiyi_api_token") or os.environ.get("JIYI_API_TOKEN")
        if not token:
            env_file = _find_env_file()
            if env_file:
                token = _read_dot_env(env_file).get("JIYI_API_TOKEN")

        model = raw.get("default_model") or os.environ.get("REASONING_MODEL") or DEFAULT_MODEL

        return cls(
            jiyi_url=raw.get("jiyi_url", DEFAULT_JIYI_URL),
            ollama_url=raw.get("ollama_url", DEFAULT_OLLAMA_URL),
            embed_adapter_url=raw.get("embed_adapter_url", DEFAULT_EMBED_ADAPTER_URL),
            jiyi_api_token=token,
            default_model=model,
        )

    def save(self) -> None:
        _save_json(
            "config.json",
            {
                "jiyi_url": self.jiyi_url,
                "ollama_url": self.ollama_url,
                "embed_adapter_url": self.embed_adapter_url,
                "default_model": self.default_model,
            },
        )


@dataclass
class Agent:
    agent_id: str
    api_key: str
    org_id: str | None = None
    label: str | None = None


@dataclass
class Session:
    session_id: str
    agent_id: str
    org_id: str | None = None
    label: str | None = None


@dataclass
class PeosStore:
    agents: list[Agent] = field(default_factory=list)
    sessions: list[Session] = field(default_factory=list)
    active_agent_id: str | None = None
    active_session_id: str | None = None
    active_model: str | None = None

    @classmethod
    def load(cls) -> "PeosStore":
        raw = _load_json("store.json")
        agents = [
            Agent(
                agent_id=a["agent_id"],
                api_key=a["api_key"],
                org_id=a.get("org_id"),
                label=a.get("label"),
            )
            for a in raw.get("agents", [])
        ]
        sessions = [
            Session(
                session_id=s["session_id"],
                agent_id=s["agent_id"],
                org_id=s.get("org_id"),
                label=s.get("label"),
            )
            for s in raw.get("sessions", [])
        ]
        return cls(
            agents=agents,
            sessions=sessions,
            active_agent_id=raw.get("active_agent_id"),
            active_session_id=raw.get("active_session_id"),
            active_model=raw.get("active_model"),
        )

    def save(self) -> None:
        _save_json(
            "store.json",
            {
                "agents": [
                    {
                        "agent_id": a.agent_id,
                        "api_key": a.api_key,
                        "org_id": a.org_id,
                        "label": a.label,
                    }
                    for a in self.agents
                ],
                "sessions": [
                    {
                        "session_id": s.session_id,
                        "agent_id": s.agent_id,
                        "org_id": s.org_id,
                        "label": s.label,
                    }
                    for s in self.sessions
                ],
                "active_agent_id": self.active_agent_id,
                "active_session_id": self.active_session_id,
                "active_model": self.active_model,
            },
        )

    def active_agent(self) -> Agent | None:
        if not self.active_agent_id:
            return None
        return next((a for a in self.agents if a.agent_id == self.active_agent_id), None)

    def active_session(self) -> Session | None:
        if not self.active_session_id:
            return None
        return next((s for s in self.sessions if s.session_id == self.active_session_id), None)

    def add_agent(self, agent: Agent) -> None:
        self.agents = [a for a in self.agents if a.agent_id != agent.agent_id]
        self.agents.append(agent)
        self.active_agent_id = agent.agent_id
        self.save()

    def add_session(self, session: Session) -> None:
        self.sessions = [s for s in self.sessions if s.session_id != session.session_id]
        self.sessions.append(session)
        self.active_session_id = session.session_id
        self.save()

    def delete_agent(self, agent_id: str) -> None:
        self.agents = [a for a in self.agents if a.agent_id != agent_id]
        if self.active_agent_id == agent_id:
            self.active_agent_id = self.agents[-1].agent_id if self.agents else None
        self.save()

    def delete_session(self, session_id: str) -> None:
        self.sessions = [s for s in self.sessions if s.session_id != session_id]
        if self.active_session_id == session_id:
            self.active_session_id = self.sessions[-1].session_id if self.sessions else None
        self.save()
