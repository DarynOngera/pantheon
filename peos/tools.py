"""Tool definitions and execution helpers for PEOS agents."""

from __future__ import annotations

from typing import Any

from peos.config import Agent, Session
from peos.jiyi import JiyiClient, JiyiError


MEMORY_WRITE_TOOL = {
    "type": "function",
    "function": {
        "name": "memory_write",
        "description": """
Persist a durable memory to Jiyi. Use this whenever you learn something that should
be remembered across turns, sessions, or agents.
- semantic: stable facts as subject-predicate-object.
- episodic: observations or events (summary string).
- working: short-term session state such as active_task, open_files, or next steps.
""".strip(),
        "parameters": {
            "type": "object",
            "properties": {
                "type": {
                    "type": "string",
                    "enum": ["semantic", "episodic", "working"],
                    "description": "Kind of memory to write.",
                },
                "content": {
                    "type": "object",
                    "description": """
Type-dependent content.
semantic: {subject, predicate, object}.
episodic: {summary}.
working: any flat map of keys and values.
""".strip(),
                },
                "scope": {
                    "type": "string",
                    "enum": ["agent_private", "session_shared", "org_shared"],
                    "description": """
agent_private: only this agent can see it.
session_shared: visible to any agent in this session.
org_shared: visible to any agent in this organization.
""".strip(),
                },
            },
            "required": ["type", "content", "scope"],
        },
    },
}


def execute_memory_write(
    jiyi: JiyiClient,
    agent: Agent,
    session: Session | None,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    memory_type = arguments.get("type")
    content = arguments.get("content", {})
    scope = arguments.get("scope", "agent_private")

    provenance = {
        "source": agent.agent_id,
        "ingestion_method": "tool_call",
        "trust_tier": "agent_derived",
    }

    try:
        result = jiyi.write_memory(
            token=agent.api_key,
            memory_type=memory_type,
            agent_id=agent.agent_id,
            content=content,
            provenance=provenance,
            scope=scope,
            session_id=session.session_id if session else None,
            org_id=session.org_id if session else agent.org_id,
        )
        return {"ok": True, "result": result}
    except JiyiError as exc:
        return {"ok": False, "error": str(exc)}


def build_system_prompt(agent: Agent, session: Session | None, context: dict[str, Any]) -> str:
    assembled = context.get("assembled_context", "")
    scopes = ", ".join(context.get("memory_scopes", ["agent_private", "session_shared", "org_shared"]))

    lines = [
        f"You are {agent.agent_id}, a personal engineering assistant for PEOS.",
    ]
    if session:
        lines.append(f"Session: {session.session_id}")
    if agent.org_id:
        lines.append(f"Organization: {agent.org_id}")
    lines.append(f"Allowed memory scopes: {scopes}")
    lines.append("")
    lines.append("Relevant memories for the current task:")
    lines.append("---")
    lines.append(assembled if assembled else "(no relevant memories yet)")
    lines.append("---")
    lines.append("")
    lines.append(
        "When you learn something durable, call the memory_write tool. "
        "Use agent_private for personal agent knowledge, session_shared for "
        "anything the user and other agents in this session should see."
    )
    return "\n".join(lines)
