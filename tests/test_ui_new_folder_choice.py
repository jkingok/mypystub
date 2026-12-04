"""New's Folder choice, which replaced the New Folder button (#398).

Skipped where toga_dummy isn't installed, such as on device.
"""

import os
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga

from mypystub import ui
from tests.support_ui import row, run, tap, titles


def new_folder(proto: ui.Prototype, app: toga.App, typed: str) -> None:
    """Open New, type `typed` as the name, and choose Folder."""
    run(app, proto.handle_new())
    assert proto.new_name is not None
    proto.new_name.value = typed
    run(app, proto.create_new_folder())


def button_texts(widget: toga.Widget) -> list[str]:
    """The text of every button in `widget`, top to bottom."""
    if isinstance(widget, toga.Button):
        return [widget.text]
    return [text for child in widget.children for text in button_texts(child)]


def test_the_new_screen_offers_a_folder(proto: ui.Prototype, app: toga.App) -> None:
    """Folder sits with Script and Project, all taking the one Name field."""
    run(app, proto.handle_new())
    texts = button_texts(app.main_window.content)  # type: ignore[arg-type]
    assert [t for t in texts if t in ("Script", "Project", "Folder", "From AI")] == [
        "Script",
        "Project",
        "Folder",
        "From AI",
    ]


def test_folder_is_made_where_you_are(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In Documents, then in a folder: each goes in the folder being browsed."""
    new_folder(proto, app, "Fresh")
    assert (docs / "Fresh").is_dir()
    assert app.main_window.content is proto.tabs  # the New screen is gone
    assert proto.new_name is None
    assert "Fresh" in titles(proto) and row(proto, "Fresh").subtitle == "🪣 Empty"

    tap(proto, "a", monkeypatch, app)
    new_folder(proto, app, "Inner")
    assert (docs / "a" / "Inner").is_dir() and not (docs / "Inner").exists()
    assert "Inner" in titles(proto)


@pytest.mark.parametrize(
    ("typed", "said"),
    [
        ("", "Enter a name for the folder."),
        (".hidden", "A name starting with a dot would be hidden from the list."),
        ("taken", "taken already exists here."),
    ],
)
def test_a_name_that_cant_be_used_keeps_the_screen(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    messages: list[tuple],
    typed: str,
    said: str,
) -> None:
    """It says why, and the New screen stays with the typing, to fix it."""
    (docs / "taken").mkdir()
    (docs / "taken" / "keep.py").write_text("x")
    new_folder(proto, app, typed)
    assert messages == [("New Folder", said)]
    assert app.main_window.content is not proto.tabs
    assert proto.new_name is not None and proto.new_name.value == typed
    assert (docs / "taken" / "keep.py").read_text() == "x"
    assert not (docs / ".hidden").exists()


def test_cancel_makes_nothing(proto: ui.Prototype, app: toga.App, docs: Path) -> None:
    """Cancelling the New screen makes no folder."""
    before = sorted(path.name for path in docs.iterdir())
    run(app, proto.handle_new())
    assert proto.new_name is not None
    proto.new_name.value = "Never"
    proto.cancel_new()
    assert sorted(path.name for path in docs.iterdir()) == before
