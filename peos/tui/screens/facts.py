"""Manual fact entry and recall screen."""

from __future__ import annotations

from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Button, Input, Select, Static


class FactsView(Widget):
    CSS = """
    #facts-screen { padding: 1 2; }
    #title { text-style: bold; height: 3; content-align: left middle; }
    #form { height: auto; }
    #form Input { margin: 0 1 1 0; }
    #result { height: 1fr; border: solid $primary; padding: 1; }
    #message { height: 2; color: $text-muted; }
    TextArea { height: 6; border: solid $primary; }
    """

    def compose(self) -> None:
        yield Vertical(
            Static("Facts — Write or Recall", id="title"),
            Horizontal(
                Button("Write Semantic", id="write-semantic-btn", variant="primary"),
                Button("Write Episodic", id="write-episodic-btn"),
                Button("Write Working", id="write-working-btn"),
                Button("Recall Context", id="recall-btn"),
                id="toolbar",
            ),
            Horizontal(
                Input(placeholder="subject / summary / key", id="field-a"),
                Input(placeholder="predicate (semantic only)", id="field-b"),
                Input(placeholder="object (semantic only)", id="field-c"),
                id="form",
            ),
            Horizontal(
                Select(
                    [(s, s) for s in ["agent_private", "session_shared", "org_shared"]],
                    value="session_shared",
                    id="scope-select",
                ),
                Select(
                    [(t, t) for t in ["human_asserted", "agent_derived", "external_untrusted"]],
                    value="human_asserted",
                    id="trust-select",
                ),
                id="selectors",
            ),
            Static("Result", id="message"),
            Static("", id="result"),
            id="facts-screen",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if btn_id == "write-semantic-btn":
            self._write_semantic()
        elif btn_id == "write-episodic-btn":
            self._write_episodic()
        elif btn_id == "write-working-btn":
            self._write_working()
        elif btn_id == "recall-btn":
            self._recall()

    def _write_semantic(self) -> None:
        subject = self.query_one("#field-a", Input).value.strip()
        predicate = self.query_one("#field-b", Input).value.strip()
        obj = self.query_one("#field-c", Input).value.strip()
        if not (subject and predicate and obj):
            self.app.notify("subject, predicate, and object are required", severity="error")
            return
        self._write_memory(
            "semantic",
            {"subject": subject, "predicate": predicate, "object": obj},
        )

    def _write_episodic(self) -> None:
        summary = self.query_one("#field-a", Input).value.strip()
        if not summary:
            self.app.notify("summary is required", severity="error")
            return
        self._write_memory("episodic", {"summary": summary})

    def _write_working(self) -> None:
        key = self.query_one("#field-a", Input).value.strip()
        value = self.query_one("#field-b", Input).value.strip()
        if not (key and value):
            self.app.notify("key and value are required", severity="error")
            return
        self._write_memory("working", {key: value})

    def _write_memory(self, memory_type: str, content: dict) -> None:
        agent = self.app.store.active_agent()
        session = self.app.store.active_session()
        if not agent:
            self.app.notify("No active agent", severity="error")
            return

        scope = self.query_one("#scope-select", Select).value
        trust = self.query_one("#trust-select", Select).value
        provenance = {
            "source": "peos_tui",
            "ingestion_method": "manual",
            "trust_tier": trust,
        }

        try:
            result = self.app.jiyi.write_memory(
                token=agent.api_key,
                memory_type=memory_type,
                agent_id=agent.agent_id,
                content=content,
                provenance=provenance,
                scope=scope,
                session_id=session.session_id if session else None,
                org_id=session.org_id if session else agent.org_id,
            )
            self._show_result(result)
            self.app.notify(f"{memory_type} memory {result.get('status', 'written')}")
        except Exception as exc:
            self.app.notify(f"Write failed: {exc}", severity="error")

    def _recall(self) -> None:
        agent = self.app.store.active_agent()
        session = self.app.store.active_session()
        if not agent or not session:
            self.app.notify("Active agent and session are required", severity="error")
            return

        task = self.query_one("#field-a", Input).value.strip()
        if not task:
            self.app.notify("Enter a recall query in the first field", severity="error")
            return

        try:
            result = self.app.jiyi.assemble_context(
                token=agent.api_key,
                agent_id=agent.agent_id,
                session_id=session.session_id,
                task=task,
                org_id=session.org_id or agent.org_id,
            )
            self._show_result(result)
        except Exception as exc:
            self.app.notify(f"Recall failed: {exc}", severity="error")

    def _show_result(self, data: dict) -> None:
        import json

        self.query_one("#result", Static).update(json.dumps(data, indent=2))
