"""Status / health-check screen."""

from __future__ import annotations

import json
import urllib.request

from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Button, Static


class StatusView(Widget):
    CSS = """
    #status-grid {
        width: 100%;
        height: auto;
        padding: 1 2;
    }

    .service-row {
        height: 3;
        layout: horizontal;
        content-align: left middle;
    }

    .service-name { width: 20; }
    .service-state { width: 10; }
    .service-detail { width: 1fr; color: $text-muted; }

    .ok { color: $success; }
    .err { color: $error; }

    #refresh-btn {
        margin: 1 2;
    }
    """

    def compose(self) -> None:
        yield Vertical(
            Static("Service Status", id="title"),
            Vertical(id="status-grid"),
            Button("Refresh", id="refresh-btn", variant="primary"),
            id="status-screen",
        )

    def on_mount(self) -> None:
        self._refresh()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-btn":
            self._refresh()

    def _refresh(self) -> None:
        grid = self.query_one("#status-grid", Vertical)
        grid.remove_children()

        jiyi = self.app.jiyi
        ollama = self.app.ollama

        jiyi_ok, jiyi_detail = self._check_jiyi(jiyi)
        ollama_ok, ollama_detail = self._check_ollama(ollama)
        embed_ok, embed_detail = self._check_embed_adapter()

        grid.mount(self._row("Jiyi HTTP", jiyi_ok, jiyi_detail))
        grid.mount(self._row("Ollama", ollama_ok, ollama_detail))
        grid.mount(self._row("Embed adapter", embed_ok, embed_detail))

        if jiyi_ok and ollama_ok:
            self.app.set_status("All core services healthy")
        else:
            self.app.set_status("Some services are unavailable")

    def _row(self, name: str, ok: bool, detail: str) -> Static:
        state = "[ OK ]" if ok else "[FAIL]"
        cls = "ok" if ok else "err"
        return Static(
            f"{name:18} [{cls}]{state}[/]  {detail}",
            classes="service-row",
        )

    def _check_jiyi(self, jiyi) -> tuple[bool, str]:
        try:
            reachable = jiyi.ping()
            return reachable, "reachable" if reachable else "unreachable"
        except Exception as exc:
            return False, str(exc)

    def _check_ollama(self, ollama) -> tuple[bool, str]:
        try:
            models = ollama.list_models()
            return True, f"{len(models)} models pulled"
        except Exception as exc:
            return False, str(exc)

    def _check_embed_adapter(self) -> tuple[bool, str]:
        try:
            with urllib.request.urlopen(
                f"{self.app.config.embed_adapter_url}/health",
                timeout=5,
            ) as resp:
                data = json.loads(resp.read())
                return True, data.get("model", "unknown")
        except Exception as exc:
            return False, str(exc)
