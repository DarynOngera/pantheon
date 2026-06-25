"""Textual TUI entry point for PEOS."""

from __future__ import annotations

import uuid

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import ContentSwitcher, Footer, Header, Label, ListItem, ListView, Static

from peos.config import Agent, PeosConfig, PeosStore, Session
from peos.jiyi import JiyiClient
from peos.ollama import OllamaClient

from peos.tui.screens.agents import AgentsView
from peos.tui.screens.chat import ChatView
from peos.tui.screens.facts import FactsView
from peos.tui.screens.sessions import SessionsView
from peos.tui.screens.status import StatusView


class SidebarItem(ListItem):
    def __init__(self, view_name: str, label: str) -> None:
        super().__init__(Label(label))
        self.view_name = view_name


class PeosApp(App):
    CSS = """
    Screen { align: center middle; }

    #main-layout { width: 100%; height: 100%; }

    #sidebar {
        width: 24;
        height: 100%;
        border: solid $primary;
        background: $surface-darken-1;
    }

    #sidebar-title {
        height: 3;
        content-align: center middle;
        text-style: bold;
        background: $primary;
        color: $text;
    }

    #content {
        width: 1fr;
        height: 100%;
        border: solid $primary;
    }

    ContentSwitcher { width: 100%; height: 100%; }

    #status-bar {
        dock: bottom;
        height: 1;
        background: $surface-darken-1;
        color: $text-muted;
        content-align: left middle;
    }

    .nav-item {
        height: 3;
        content-align: left middle;
        padding: 0 1;
    }

    .nav-item:hover { background: $primary-darken-2; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("1", "view_chat", "Chat"),
        ("2", "view_agents", "Agents"),
        ("3", "view_sessions", "Sessions"),
        ("4", "view_facts", "Facts"),
        ("5", "view_status", "Status"),
    ]

    config: PeosConfig
    store: PeosStore
    jiyi: JiyiClient
    ollama: OllamaClient

    active_agent_label = reactive("no agent")
    active_session_label = reactive("no session")

    def __init__(self) -> None:
        self.config = PeosConfig.load()
        self.store = PeosStore.load()
        self.jiyi = JiyiClient(self.config.jiyi_url, self.config.jiyi_api_token)
        self.ollama = OllamaClient(self.config.ollama_url)
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="main-layout"):
            with Vertical(id="sidebar"):
                yield Static("PEOS", id="sidebar-title")
                nav = ListView(
                    SidebarItem("chat", "1  Chat"),
                    SidebarItem("agents", "2  Agents"),
                    SidebarItem("sessions", "3  Sessions"),
                    SidebarItem("facts", "4  Facts"),
                    SidebarItem("status", "5  Status"),
                    id="nav",
                )
                yield nav
                yield Static("Agent:  --\nSession: --", id="context-info", classes="nav-item")
            with Vertical(id="content"):
                with ContentSwitcher(initial="chat"):
                    yield ChatView(id="chat")
                    yield AgentsView(id="agents")
                    yield SessionsView(id="sessions")
                    yield FactsView(id="facts")
                    yield StatusView(id="status")
        yield Static("Ready", id="status-bar")
        yield Footer()

    def on_mount(self) -> None:
        self._update_context_labels()
        if not self.config.jiyi_api_token:
            self.notify(
                "No JIYI_API_TOKEN found. Set it in phase1/.env or ~/.config/peos/config.json",
                severity="error",
                timeout=10,
            )

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if isinstance(item, SidebarItem):
            self._switch_view(item.view_name)

    def _switch_view(self, name: str) -> None:
        switcher = self.query_one(ContentSwitcher)
        switcher.current = name
        self.query_one("#nav", ListView).index = ["chat", "agents", "sessions", "facts", "status"].index(name)

    def watch_active_agent_label(self, value: str) -> None:
        try:
            info = self.query_one("#context-info", Static)
            session = self.active_session_label
            info.update(f"Agent:   {value}\nSession: {session}")
        except Exception:
            pass

    def watch_active_session_label(self, value: str) -> None:
        try:
            info = self.query_one("#context-info", Static)
            agent = self.active_agent_label
            info.update(f"Agent:   {agent}\nSession: {value}")
        except Exception:
            pass

    def _update_context_labels(self) -> None:
        agent = self.store.active_agent()
        session = self.store.active_session()
        self.active_agent_label = agent.agent_id if agent else "no agent"
        self.active_session_label = session.session_id if session else "no session"

    def set_active_agent(self, agent: Agent) -> None:
        self.store.active_agent_id = agent.agent_id
        self.store.save()
        self._update_context_labels()

    def set_active_session(self, session: Session) -> None:
        self.store.active_session_id = session.session_id
        self.store.save()
        self._update_context_labels()

    def create_agent(self, agent_id: str, org_id: str | None = None, label: str | None = None) -> Agent:
        result = self.jiyi.create_agent_key(agent_id, org_id)
        agent = Agent(
            agent_id=agent_id,
            api_key=result["api_key"],
            org_id=org_id,
            label=label or agent_id,
        )
        self.store.add_agent(agent)
        self.set_active_agent(agent)
        return agent

    def create_session(self, session_id: str | None, agent_id: str, org_id: str | None = None, label: str | None = None) -> Session:
        sid = session_id or uuid.uuid4().hex[:12]
        session = Session(
            session_id=sid,
            agent_id=agent_id,
            org_id=org_id,
            label=label or sid,
        )
        self.store.add_session(session)
        self.set_active_session(session)
        return session

    def action_view_chat(self) -> None:
        self._switch_view("chat")

    def action_view_agents(self) -> None:
        self._switch_view("agents")

    def action_view_sessions(self) -> None:
        self._switch_view("sessions")

    def action_view_facts(self) -> None:
        self._switch_view("facts")

    def action_view_status(self) -> None:
        self._switch_view("status")

    def set_status(self, message: str) -> None:
        try:
            self.query_one("#status-bar", Static).update(message)
        except Exception:
            pass


def main() -> None:
    PeosApp().run()


if __name__ == "__main__":
    main()
