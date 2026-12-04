"""The takeover_better_back example: Back where the platform puts it.

With the stand-in iOS bar (tests/support_back_ios.py). Skipped where toga_dummy
isn't installed, such as on device.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

pytest.importorskip("toga_dummy")

import toga

import mypystub
from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack
from togax_jkingok import _ios_back, back

EXAMPLE = (
    Path(mypystub.__file__).parent
    / "resources/examples/takeover/takeover_better_back.py"
)


def example() -> ModuleType:
    spec = importlib.util.spec_from_file_location("takeover_better_back", EXAMPLE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def buttons(root: toga.Widget) -> list[str]:
    found = [str(root.text)] if isinstance(root, toga.Button) else []
    for child in getattr(root, "children", None) or []:
        found += buttons(child)
    return found


def test_on_ios_back_is_the_bar_and_hands_the_screen_back(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh(monkeypatch)
    proto._back_added = False
    bar = NavigationItem()
    as_ios(monkeypatch, fake_window(bar))
    fresh_stack(proto)
    proto.apply_back()
    launcher = app.main_window.content
    example().take_over(app)
    assert "‹ Back" not in buttons(app.main_window.content)
    assert bar.leftBarButtonItem is not None  # the prototype's Back, over ours
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again


def test_on_desktop_back_is_a_button(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    fresh_stack(proto)
    launcher = app.main_window.content
    example().take_over(app)
    assert "‹ Back" in buttons(app.main_window.content)
    row = app.main_window.content.children[0]
    row.children[0]._impl.simulate_press()
    assert app.main_window.content is launcher
