"""An error from a script's own code on the main thread fails its run.

A script that schedules its screen and returns has finished its body before
the screen is built; if building raises, the run still ends with ❌.
"""

from pathlib import Path

import pytest
import toga

from mypystub import ui
from tests.support_loop_errors import loop_errors_reported_fixture  # noqa: F401
from tests.support_ui import tap, wait_for

BROKEN = """\
import toga

def build():
    raise TypeError("Unknown style property 'padding'")

toga.App.app.loop.call_soon_threadsafe(build)
"""


@pytest.mark.usefixtures("loop_errors_reported")
def test_a_main_thread_error_fails_the_run(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialogs: list[str] = []

    async def error(text: str, title: str | None = None) -> None:
        dialogs.append(text)

    monkeypatch.setattr(proto, "error", error)
    (docs / "broken.py").write_text(BROKEN)
    proto.reload_menu(proto.script_list)
    tap(proto, "broken", monkeypatch, app)
    wait_for(app, lambda: not proto.running)
    assert proto.script_activity.text.text == "❌ Failed: TypeError"
    assert dialogs == []  # reported once, when raised, not again at the end
    assert "padding" in proto.error_text.value


@pytest.mark.usefixtures("loop_errors_reported")
def test_a_clean_run_after_it_finishes(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (docs / "broken.py").write_text(BROKEN)
    (docs / "fine.py").write_text("print('fine')\n")
    proto.reload_menu(proto.script_list)
    monkeypatch.setattr(proto, "error", lambda *a, **k: _done())
    tap(proto, "broken", monkeypatch, app)
    wait_for(app, lambda: not proto.running)
    tap(proto, "fine", monkeypatch, app)
    wait_for(app, lambda: not proto.running and "fine" in proto.print_text.value)
    assert proto.script_activity.text.text == "✅ Finished"


async def _done() -> None:
    pass
