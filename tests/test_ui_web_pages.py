"""Opening a web app: a single page directly, its console to the Script tab (#372)."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
import toga

from mypystub import scan, ui, ui_web, web_console
from tests.support_ui import fresh_stack, run


def web_row(path: Path) -> Any:
    entry = scan.scan_all_prototypes(path.parent)
    found = next(r for r in entry if r.get("project_dir") == path)
    return type("Row", (), found)()


def pushed(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    screens: list[Any] = []
    monkeypatch.setattr(
        proto,
        "push_screen",
        lambda title, content, on_back=None: screens.append((title, content, on_back)),
    )
    monkeypatch.setattr(proto, "pop_screen", lambda: None)
    return screens


def view_of(content: toga.Widget) -> toga.WebView:
    return next(w for w in content.children if isinstance(w, toga.WebView))


def test_a_single_page_is_set_as_content(
    proto: ui.Prototype, app: toga.App, tmp_path: Path, monkeypatch
) -> None:
    fresh_stack(proto)
    page = tmp_path / "Klondike Solitaire.html"
    page.write_text("<html><head><title>K</title></head><body>cards</body></html>")
    screens = pushed(proto, monkeypatch)
    set_to: list[tuple[str | None, str]] = []
    monkeypatch.setattr(
        toga.WebView,
        "set_content",
        lambda self, root, html: set_to.append((root, html)),
    )
    proto.open_web_app(web_row(page))
    view_of(screens[0][1])
    [(root, content)] = set_to  # given once, when the view was made
    assert root == ui_web.PAGE_ROOT
    assert "cards" in content and web_console.BUFFER in content
    screens[0][2]()  # Back


def test_a_folder_app_is_still_served(
    proto: ui.Prototype, app: toga.App, tmp_path: Path, monkeypatch
) -> None:
    fresh_stack(proto)
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<p>site</p>")
    screens = pushed(proto, monkeypatch)
    proto.open_web_app(web_row(site))
    view = view_of(screens[0][1])
    assert str(view.url).startswith("http://127.0.0.1:")
    screens[0][2]()  # Back stops the server


class FakeView:
    """Answers DRAIN with the given results, one per poll."""

    def __init__(self, results: list[Any]) -> None:
        self.results = results
        self.sent: list[str] = []

    async def evaluate_javascript(self, script: str) -> Any:
        self.sent.append(script)
        if script == web_console.SHIM:
            return None
        return self.results.pop(0) if self.results else "[]"


def test_messages_reach_the_script_tab_and_back_shows_it(
    proto: ui.Prototype, app: toga.App, monkeypatch
) -> None:
    monkeypatch.setattr(ui_web, "POLL", 0)
    proto.running = False
    view = FakeView(
        [
            None,  # a served page without the shim yet: it's added
            json.dumps([{"level": "log", "text": "dealt"}]),
            json.dumps([{"level": "error", "text": "TypeError: x is undefined"}]),
        ]
    )
    console = ui_web._Console(proto, view, inline=False)  # type: ignore[arg-type]

    async def go() -> None:
        console.start("Klondike")
        for _ in range(20):
            await asyncio.sleep(0)
            if console.errors:
                break
        console.stop()

    run(app, go())
    assert web_console.SHIM in view.sent
    assert "dealt\n" in str(proto.print_text.value)
    assert "error: TypeError: x is undefined" in str(proto.error_text.value)
    assert console.errors


def test_a_running_script_keeps_the_script_tab(
    proto: ui.Prototype, app: toga.App, monkeypatch
) -> None:
    proto.print_text.value = "the script's output"
    monkeypatch.setattr(proto, "running", True, raising=False)
    console = ui_web._Console(proto, FakeView([]), inline=True)  # type: ignore[arg-type]
    console.to_tab = not proto.running
    console.show("Page", web_console.Message("log", "from the page"))
    assert proto.print_text.value == "the script's output"
    proto.running = False


class FakeConsole:
    def __init__(self) -> None:
        self.written: list[tuple[str, str]] = []

    def write(self, data: str, *, stream: str = "stdout") -> None:
        self.written.append((stream, data))


def test_with_the_experimental_console_it_all_goes_there(
    proto: ui.Prototype, app: toga.App, monkeypatch
) -> None:
    fake = FakeConsole()
    chosen: list[bool] = []
    monkeypatch.setattr(proto, "choose_output", lambda: chosen.append(True))
    monkeypatch.setattr(type(proto), "experimental_console", property(lambda s: True))
    monkeypatch.setattr(type(proto), "console_widget", property(lambda s: fake))
    proto.running = False
    console = ui_web._Console(proto, FakeView([]), inline=True)  # type: ignore[arg-type]
    console.start("Page")
    console.stop()
    console.show("Page", web_console.Message("log", "dealt"))
    console.show("Page", web_console.Message("error", "boom"))
    assert chosen == [True]  # the output is picked as for a run
    assert fake.written == [("stdout", "dealt\n"), ("stderr", "error: boom\n")]
    assert console.errors
