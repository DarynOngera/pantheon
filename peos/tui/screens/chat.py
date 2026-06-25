"""Chat screen with Jiyi memory-aware conversation."""

from __future__ import annotations

import threading

from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Button, Input, Select, Static

from peos.config import Agent, Session
from peos.ollama import OllamaMessage, OllamaResponse
from peos.tools import MEMORY_WRITE_TOOL, build_system_prompt, execute_memory_write


class ChatView(Widget):
    CSS = """
    #chat-screen { padding: 1 2; }
    #title { text-style: bold; height: 3; content-align: left middle; }
    #toolbar { height: auto; margin-bottom: 1; }
    #chat-log {
        height: 1fr;
        border: solid $primary;
        padding: 1;
        background: $surface-darken-1;
    }
    .message { margin: 1 0; }
    .user { color: $primary-lighten-2; }
    .assistant { color: $text; }
    .tool { color: $warning; }
    .system { color: $text-muted; }
    #input-row { height: auto; margin-top: 1; }
    #message-input { width: 1fr; }
    """

    BINDINGS = [
        ("enter", "send", "Send"),
    ]

    def __init__(self, *args, **kwargs) -> None:
        self.messages: list[OllamaMessage] = []
        super().__init__(*args, **kwargs)

    def compose(self) -> None:
        yield Vertical(
            Static("Chat", id="title"),
            Horizontal(
                Select([], id="model-select", prompt="Model"),
                Button("Refresh models", id="refresh-models-btn"),
                Button("Clear", id="clear-btn"),
                id="toolbar",
            ),
            Vertical(id="chat-log"),
            Horizontal(
                Input(placeholder="Message...", id="message-input"),
                Button("Send", id="send-btn", variant="primary"),
                id="input-row",
            ),
            id="chat-screen",
        )

    def on_mount(self) -> None:
        self._refresh_models()
        self._render_log()

    def _refresh_models(self) -> None:
        select = self.query_one("#model-select", Select)
        current = self.app.store.active_model or self.app.config.default_model
        try:
            models = self.app.ollama.list_models()
            if not models:
                self.app.notify("Ollama returned no models", severity="warning")
                models = [current]
        except Exception as exc:
            self.app.notify(f"Could not list Ollama models: {exc}", severity="error")
            models = [current]

        options = [(m, m) for m in models]
        select.set_options(options)
        select.value = current if current in models else models[0]

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "send-btn":
            self._send()
        elif event.button.id == "clear-btn":
            self.messages.clear()
            self._render_log()
        elif event.button.id == "refresh-models-btn":
            self._refresh_models()

    def action_send(self) -> None:
        self._send()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "message-input":
            self._send()

    def _send(self) -> None:
        input_widget = self.query_one("#message-input", Input)
        text = input_widget.value.strip()
        if not text:
            return
        input_widget.value = ""

        agent = self.app.store.active_agent()
        session = self.app.store.active_session()
        if not agent or not session:
            self.app.notify("Activate an agent and session first", severity="error")
            return

        model = self.query_one("#model-select", Select).value
        if not model:
            self.app.notify("Select a model", severity="error")
            return

        self.app.store.active_model = model
        self.app.store.save()

        self._add_message_safe("user", text)
        self._set_status_safe(f"Assembling context for {agent.agent_id} / {session.session_id}...")

        def run_chat() -> None:
            try:
                context = self.app.jiyi.assemble_context(
                    token=agent.api_key,
                    agent_id=agent.agent_id,
                    session_id=session.session_id,
                    task=text,
                    org_id=session.org_id or agent.org_id,
                )
                system = build_system_prompt(agent, session, context)
                self._set_status_safe(f"Talking to {model}...")

                response = self.app.ollama.chat(
                    model=model,
                    messages=[OllamaMessage("user", text)],
                    tools=[MEMORY_WRITE_TOOL],
                    system=system,
                )

                if response.content:
                    self._add_message_safe("assistant", response.content)

                tool_results = self._handle_tool_calls(agent, session, response)
                if tool_results:
                    self._show_tool_calls_safe(response.tool_calls)
                    follow_up = self.app.ollama.chat(
                        model=model,
                        messages=[
                            OllamaMessage("user", text),
                            OllamaMessage("assistant", response.content or "", response.tool_calls),
                            OllamaMessage("user", f"Tool results:\n{tool_results}"),
                        ],
                        system=system,
                    )
                    if follow_up.content:
                        self._add_message_safe("assistant", follow_up.content)

                self._set_status_safe("Ready")
            except Exception as exc:
                self._set_status_safe(f"Error: {exc}")
                self._notify_safe(str(exc), "error")

        self.run_worker(run_chat, thread=True)

    def _handle_tool_calls(
        self,
        agent: Agent,
        session: Session,
        response: OllamaResponse,
    ) -> str:
        if not response.tool_calls:
            return ""

        results: list[str] = []
        for call in response.tool_calls:
            func = call.get("function", {})
            name = func.get("name", "")
            args = func.get("arguments", {})
            if name == "memory_write":
                result = execute_memory_write(self.app.jiyi, agent, session, args)
                results.append(f"memory_write: {result}")
            else:
                results.append(f"unknown tool {name}")
        return "\n".join(results)

    def _show_tool_calls_safe(self, tool_calls: list[dict]) -> None:
        for call in tool_calls:
            func = call.get("function", {})
            name = func.get("name", "")
            args = func.get("arguments", {})
            self._add_message_safe("tool", f"[tool] {name}({args})")

    def _run_on_app_thread(self, fn) -> None:
        if threading.get_ident() == self.app._thread_id:
            fn()
        else:
            self.app.call_from_thread(fn)

    def _add_message_safe(self, role: str, content: str) -> None:
        def update():
            self.messages.append(OllamaMessage(role, content))
            self._render_log()
        self._run_on_app_thread(update)

    def _set_status_safe(self, message: str) -> None:
        self._run_on_app_thread(lambda: self.app.set_status(message))

    def _notify_safe(self, message: str, severity: str) -> None:
        self._run_on_app_thread(lambda: self.app.notify(message, severity=severity))

    def _add_message(self, role: str, content: str) -> None:
        self.messages.append(OllamaMessage(role, content))
        self._render_log()

    def _render_log(self) -> None:
        log = self.query_one("#chat-log", Vertical)
        log.remove_children()
        for msg in self.messages:
            role_class = msg.role if msg.role in ("user", "assistant", "tool", "system") else "system"
            label = msg.role.upper()
            log.mount(
                Static(
                    f"[{label}] {msg.content}",
                    classes=f"message {role_class}",
                )
            )
        try:
            log.scroll_end(animate=False)
        except Exception:
            pass
