"""Agent onboarding and management screen."""

from __future__ import annotations

from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Button, DataTable, Input, Static

from peos.config import Agent


class AgentsView(Widget):
    CSS = """
    #agents-screen { padding: 1 2; }
    #title { text-style: bold; height: 3; content-align: left middle; }
    #toolbar { height: auto; margin-bottom: 1; }
    #form { height: auto; }
    #form Input { margin: 0 1 1 0; }
    #message { height: 3; color: $text-muted; }
    DataTable { height: 1fr; border: solid $primary; }
    """

    def compose(self) -> None:
        yield Vertical(
            Static("Agents", id="title"),
            Horizontal(
                Button("Create", id="create-btn", variant="primary"),
                Button("Refresh", id="refresh-btn"),
                Button("Set Active", id="activate-btn"),
                Button("Delete", id="delete-btn", variant="error"),
                id="toolbar",
            ),
            Vertical(
                Horizontal(
                    Input(placeholder="agent_id", id="agent-id"),
                    Input(placeholder="org_id (optional)", id="org-id"),
                    Input(placeholder="label (optional)", id="label"),
                    id="form",
                ),
                id="form-container",
            ),
            Static("Select an agent and click Set Active to use it.", id="message"),
            DataTable(id="agents-table"),
            id="agents-screen",
        )

    def on_mount(self) -> None:
        table = self.query_one("#agents-table", DataTable)
        table.add_columns("Active", "Agent ID", "Org", "Label", "API Key")
        self._refresh_table()

    def _refresh_table(self) -> None:
        table = self.query_one("#agents-table", DataTable)
        table.clear()
        active_id = self.app.store.active_agent_id
        for agent in self.app.store.agents:
            marker = "*" if agent.agent_id == active_id else ""
            key_preview = agent.api_key[:8] + "..." if len(agent.api_key) > 12 else agent.api_key
            table.add_row(
                marker,
                agent.agent_id,
                agent.org_id or "",
                agent.label or "",
                key_preview,
                key=agent.agent_id,
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if btn_id == "refresh-btn":
            self._refresh_table()
        elif btn_id == "create-btn":
            self._create_agent()
        elif btn_id == "activate-btn":
            self._activate_agent()
        elif btn_id == "delete-btn":
            self._delete_agent()

    def _create_agent(self) -> None:
        agent_id = self.query_one("#agent-id", Input).value.strip()
        org_id = self.query_one("#org-id", Input).value.strip() or None
        label = self.query_one("#label", Input).value.strip() or None

        if not agent_id:
            self.app.notify("agent_id is required", severity="error")
            return

        try:
            agent = self.app.create_agent(agent_id, org_id, label)
            self.app.notify(f"Agent '{agent.agent_id}' created and activated")
            self._refresh_table()
        except Exception as exc:
            self.app.notify(f"Failed to create agent: {exc}", severity="error")

    def _selected_agent_id(self) -> str | None:
        table = self.query_one("#agents-table", DataTable)
        coord = table.cursor_coordinate
        if coord is None or coord.row < 0:
            return None
        return table.coordinate_to_cell_key(coord).row_key.value

    def _activate_agent(self) -> None:
        agent_id = self._selected_agent_id()
        if not agent_id:
            self.app.notify("Select an agent first", severity="warning")
            return
        agent = next((a for a in self.app.store.agents if a.agent_id == agent_id), None)
        if agent:
            self.app.set_active_agent(agent)
            self._refresh_table()
            self.app.notify(f"Activated agent '{agent.agent_id}'")

    def _delete_agent(self) -> None:
        agent_id = self._selected_agent_id()
        if not agent_id:
            self.app.notify("Select an agent first", severity="warning")
            return
        self.app.store.delete_agent(agent_id)
        self._refresh_table()
        self.app.notify(f"Deleted agent '{agent_id}'")
