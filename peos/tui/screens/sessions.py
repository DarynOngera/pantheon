"""Session management screen."""

from __future__ import annotations

from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Button, DataTable, Input, Static

from peos.config import Session


class SessionsView(Widget):
    CSS = """
    #sessions-screen { padding: 1 2; }
    #title { text-style: bold; height: 3; content-align: left middle; }
    #toolbar { height: auto; margin-bottom: 1; }
    #form { height: auto; }
    #form Input { margin: 0 1 1 0; }
    #message { height: 3; color: $text-muted; }
    DataTable { height: 1fr; border: solid $primary; }
    """

    def compose(self) -> None:
        yield Vertical(
            Static("Sessions", id="title"),
            Horizontal(
                Button("Create", id="create-btn", variant="primary"),
                Button("Refresh", id="refresh-btn"),
                Button("Set Active", id="activate-btn"),
                Button("Delete", id="delete-btn", variant="error"),
                id="toolbar",
            ),
            Vertical(
                Horizontal(
                    Input(placeholder="session_id (optional, random if empty)", id="session-id"),
                    Input(placeholder="label (optional)", id="label"),
                    id="form",
                ),
                id="form-container",
            ),
            Static("Select a session and click Set Active to use it in Chat.", id="message"),
            DataTable(id="sessions-table"),
            id="sessions-screen",
        )

    def on_mount(self) -> None:
        table = self.query_one("#sessions-table", DataTable)
        table.add_columns("Active", "Session ID", "Agent", "Org", "Label")
        self._refresh_table()

    def _refresh_table(self) -> None:
        table = self.query_one("#sessions-table", DataTable)
        table.clear()
        active_id = self.app.store.active_session_id
        for session in self.app.store.sessions:
            marker = "*" if session.session_id == active_id else ""
            table.add_row(
                marker,
                session.session_id,
                session.agent_id,
                session.org_id or "",
                session.label or "",
                key=session.session_id,
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if btn_id == "refresh-btn":
            self._refresh_table()
        elif btn_id == "create-btn":
            self._create_session()
        elif btn_id == "activate-btn":
            self._activate_session()
        elif btn_id == "delete-btn":
            self._delete_session()

    def _create_session(self) -> None:
        session_id = self.query_one("#session-id", Input).value.strip() or None
        label = self.query_one("#label", Input).value.strip() or None
        agent = self.app.store.active_agent()
        if not agent:
            self.app.notify("Create or activate an agent first", severity="error")
            return

        try:
            session = self.app.create_session(session_id, agent.agent_id, agent.org_id, label)
            self.app.notify(f"Session '{session.session_id}' created and activated")
            self._refresh_table()
        except Exception as exc:
            self.app.notify(f"Failed to create session: {exc}", severity="error")

    def _selected_session_id(self) -> str | None:
        table = self.query_one("#sessions-table", DataTable)
        coord = table.cursor_coordinate
        if coord is None or coord.row < 0:
            return None
        return table.coordinate_to_cell_key(coord).row_key.value

    def _activate_session(self) -> None:
        session_id = self._selected_session_id()
        if not session_id:
            self.app.notify("Select a session first", severity="warning")
            return
        session = next((s for s in self.app.store.sessions if s.session_id == session_id), None)
        if session:
            self.app.set_active_session(session)
            self._refresh_table()
            self.app.notify(f"Activated session '{session.session_id}'")

    def _delete_session(self) -> None:
        session_id = self._selected_session_id()
        if not session_id:
            self.app.notify("Select a session first", severity="warning")
            return
        self.app.store.delete_session(session_id)
        self._refresh_table()
        self.app.notify(f"Deleted session '{session_id}'")
