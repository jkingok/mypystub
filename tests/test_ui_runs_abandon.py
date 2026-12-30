"""A run that never ends can be given up on, so another can start.

A takeover script whose main-thread setup raises (as the examples did once
Toga 0.6.0 removed Pack's ``padding``) waits forever for a Back that will never
come. Asked to run something else, the user can stop waiting for it instead of
ending the app.
"""

from pathlib import Path

import pytest
import toga

from mypystub import ui
from mypystub.run_status import STOPPED
from tests.support_ui import tap, wait_for

STUCK = """\
import threading
import toga

ev = threading.Event()

def startup():
    raise TypeError("Unknown style property 'padding'")

toga.App.app.loop.call_soon_threadsafe(startup)
ev.wait()
"""


@pytest.fixture
def answers(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """What the user answers when asked to stop waiting; the questions asked."""
    given: list[bool] = []
    asked: list[str] = []

    async def ask(title: str, text: str) -> bool:
        asked.append(text)
        return given.pop(0)

    monkeypatch.setattr(proto, "ask", ask)
    monkeypatch.setattr(proto, "asked", asked, raising=False)
    return given


def stuck_run(proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch) -> None:
    (docs / "stuck.py").write_text(STUCK)
    (docs / "other.py").write_text("print('other ran')\n")
    proto.reload_menu(proto.script_list)
    tap(proto, "stuck", monkeypatch, app)
    wait_for(app, lambda: proto.run_context is not None)
    assert proto.running


def test_stop_waiting_and_run_the_other(
    proto: ui.Prototype, app: toga.App, docs: Path, answers: list[bool], monkeypatch
) -> None:
    stuck_run(proto, app, docs, monkeypatch)
    stuck_id = proto.run_id
    answers.append(True)
    tap(proto, "other", monkeypatch, app)
    assert "stuck is still running" in proto.asked[0]  # type: ignore[attr-defined]
    assert "run other?" in proto.asked[0]  # type: ignore[attr-defined]
    wait_for(app, lambda: "other ran" in proto.print_text.value)
    wait_for(app, lambda: not proto.running)
    assert proto.run_id > stuck_id + 1  # abandoned, then the new run's own id


def test_keep_waiting_leaves_it_running(
    proto: ui.Prototype, app: toga.App, docs: Path, answers: list[bool], monkeypatch
) -> None:
    stuck_run(proto, app, docs, monkeypatch)
    answers.append(False)
    tap(proto, "other", monkeypatch, app)
    assert proto.running
    assert "other ran" not in proto.print_text.value
    proto.abandon_run()  # or its input() hook stays for the tests after this


def test_abandoning_restores_the_process_and_says_stopped(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch
) -> None:
    import sys

    stuck_run(proto, app, docs, monkeypatch)
    context = proto.run_context
    proto.abandon_run()
    assert not proto.running and proto.run_context is None
    assert context._saved is None  # closed: argv, path, cwd and so on restored
    assert sys.argv[0] != str(docs / "stuck.py")
    assert proto.script_activity.text.text == STOPPED
