"""Screens leave out their own Back where the platform has one (ui_base.back_row).

Android's Back and the iOS navigation bar's do a screen's Back already, so its
own "‹ Back" (or the New screen's Cancel) would be a second one. The row is
left out, not hidden, so it leaves no gap. Skipped where toga_dummy isn't
installed, such as on device.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_ui import fresh_stack, run
from togax_jkingok import back

BACKS = {"‹ Back", "Cancel"}


def widgets(root: toga.Widget) -> list[toga.Widget]:
    """`root` and everything inside it."""
    found = [root]
    for child in getattr(root, "children", None) or []:
        found += widgets(child)
    return found


def back_buttons(root: toga.Widget) -> list[toga.Button]:
    return [w for w in widgets(root) if isinstance(w, toga.Button) and w.text in BACKS]


def empty_rows(root: toga.Widget) -> list[toga.Widget]:
    return [
        w
        for w in widgets(root)
        if isinstance(w, toga.Box) and not w.children and w.style.flex == 0
    ]


def open_setup(proto: ui.Prototype, app: toga.App) -> None:
    proto.open_setup_page(next(iter(proto.SETUP_PAGES)))


def open_page(proto: ui.Prototype, app: toga.App) -> None:
    proto.show_page("Info", "<p>Hello</p>")


def open_new(proto: ui.Prototype, app: toga.App) -> None:
    run(app, proto.handle_new())


def open_new_details(proto: ui.Prototype, app: toga.App) -> None:
    run(app, proto.handle_new())
    proto.new_name.value = "My Tool"  # type: ignore[union-attr]
    run(app, proto.create_new_script())


def open_new_from_ai(proto: ui.Prototype, app: toga.App) -> None:
    run(app, proto.handle_new_from_ai())


SCREENS = [open_setup, open_page, open_new, open_new_details, open_new_from_ai]


@pytest.mark.parametrize("platform", ["ios", "android"])
@pytest.mark.parametrize("show", SCREENS)
def test_left_out_with_the_platforms_back(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    show: Callable[[ui.Prototype, toga.App], Any],
) -> None:
    monkeypatch.setattr(back, "PLATFORM", platform)
    fresh_stack(proto)
    show(proto, app)
    content = app.main_window.content
    assert content is not proto.tabs
    assert back_buttons(content) == []
    assert empty_rows(content) == []  # no gap where the row was


@pytest.mark.parametrize("show", SCREENS)
def test_kept_on_desktop(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
    show: Callable[[ui.Prototype, toga.App], Any],
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    fresh_stack(proto)
    show(proto, app)
    assert len(back_buttons(app.main_window.content)) == 1


def test_the_platforms_back_does_what_the_button_did(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Back from the details keeps the name typed; Back from New clears it."""
    monkeypatch.setattr(back, "PLATFORM", "ios")
    fresh_stack(proto)
    open_new_details(proto, app)
    assert proto.handle_back()
    assert proto.new_details == {} and proto.new_name is not None
    assert proto.handle_back()
    assert proto.new_name is None
    assert app.main_window.content is proto.tabs
