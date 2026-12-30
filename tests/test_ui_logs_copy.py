"""The Logs tab's button that copies the whole log to the clipboard."""

import io
import os
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga

from mypystub import logfile, ui, ui_output
from tests.support_ui import run


@pytest.fixture
def log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> logfile.LogRedirector:
    """An empty log, made the app's current one."""
    redirector = logfile.LogRedirector(tmp_path / "app.log", terminal=io.StringIO())
    monkeypatch.setattr(logfile, "_current", redirector)
    return redirector


@pytest.fixture
def said(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What the launcher's dialogs said."""
    messages: list[str] = []

    async def record(text: str, title: str | None = None) -> None:
        messages.append(text)

    monkeypatch.setattr(proto, "info", record)
    monkeypatch.setattr(proto, "error", record)
    return messages


def test_it_copies_the_log_as_it_is_now(
    proto: ui.Prototype,
    app: toga.App,
    log: logfile.LogRedirector,
    said: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Including what was logged since the tab was loaded, even a part line."""
    copied: list[str] = []
    monkeypatch.setattr(
        ui_output.clipboard, "write_text", lambda t: copied.append(t) or True
    )
    log.write("first é\n")
    proto.reload_logs(proto.tabs)
    log.write("added since")
    run(app, proto.handle_log_copy(proto.tabs))
    assert copied == ["first é\nadded since"]
    assert said == ["The log is on the clipboard."]


def test_an_empty_log_leaves_the_clipboard_alone(
    proto: ui.Prototype,
    app: toga.App,
    log: logfile.LogRedirector,
    said: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    copied: list[str] = []
    monkeypatch.setattr(
        ui_output.clipboard, "write_text", lambda t: copied.append(t) or True
    )
    run(app, proto.handle_log_copy(proto.tabs))
    assert copied == [] and said == ["The log is empty."]


@pytest.mark.parametrize("raises", [False, True])
def test_a_log_that_cant_be_copied_points_to_share(
    proto: ui.Prototype,
    app: toga.App,
    log: logfile.LogRedirector,
    said: list[str],
    monkeypatch: pytest.MonkeyPatch,
    raises: bool,
) -> None:
    """Android raises for text too big for its clipboard (about 1 MB)."""

    def write_text(text: str) -> bool:
        if raises:
            raise RuntimeError("TransactionTooLargeException")
        return False

    monkeypatch.setattr(ui_output.clipboard, "write_text", write_text)
    log.write("line\n")
    run(app, proto.handle_log_copy(proto.tabs))
    assert len(said) == 1 and ui.LOG_SHARE in said[0]
