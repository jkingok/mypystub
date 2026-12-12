"""The takeover examples use the platform's Back, where it has one.

On iOS (the stand-in bar from tests/support_back_ios.py) a takeover leaves out
its own Back buttons and the bar's ‹ goes back, a level at a time, to the
launcher. On a desktop the buttons stay. Skipped where toga_dummy isn't
installed, such as on device.
"""

import importlib.util
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import app as launcher_app
from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack, wait_for
from togax_jkingok import _ios_back, back

EXAMPLES = Path(ui.__file__).parent / "resources" / "examples"
BACKS = {"Back", "⬅ Back", "Back to list", "New search", "Results"}


def load(relative: str) -> ModuleType:
    """The example at `relative`, imported afresh."""
    path = EXAMPLES / relative
    spec = importlib.util.spec_from_file_location(path.stem.replace(" ", "_"), path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def buttons(root: Any) -> set[str]:
    """The text of every button under `root`."""
    found = {str(root.text)} if isinstance(root, toga.Button) else set()
    for child in getattr(root, "children", None) or []:
        found |= buttons(child)
    return found


@pytest.fixture
def launcher(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> toga.Widget:
    """The launcher's screen, with the examples' unstack_from on the app."""
    monkeypatch.setattr(
        type(app),
        "unstack_from",
        staticmethod(launcher_app.MyApp.unstack_from),
        raising=False,
    )
    fresh_stack(proto)
    return app.main_window.content


@pytest.fixture
def ios(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, launcher: toga.Widget
) -> NavigationItem:
    """Back as on iOS, with the launcher's handler added first."""
    fresh(monkeypatch)
    proto._back_added = False
    bar = NavigationItem()
    as_ios(monkeypatch, fake_window(bar))
    proto.apply_back()
    return bar


def offline(*args: Any) -> Any:
    raise OSError("offline in tests")


def startup_into(relative: str) -> Callable[[toga.App], None]:
    """The example's start-up inside the launcher, with no network."""
    module = load(relative)
    if hasattr(module, "get_weather"):
        module.get_weather = offline
    return module.startup_into


ONE_LEVEL = [
    "contrib/claude/mpg to l100km.py",
    "contrib/claude/Snake Game.py",
    "contrib/claude/place explorer.py",
    "contrib/claude/place explorer v2.py",
]


@pytest.mark.parametrize("relative", ONE_LEVEL)
def test_one_screen_goes_back_with_the_bar(
    relative: str, ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    startup_into(relative)(app)
    assert not buttons(app.main_window.content) & BACKS
    assert ios.leftBarButtonItem is not None
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again


@pytest.mark.parametrize("relative", ONE_LEVEL)
def test_one_screen_keeps_its_button_on_desktop(
    relative: str,
    app: toga.App,
    launcher: toga.Widget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    startup_into(relative)(app)
    assert buttons(app.main_window.content) & BACKS


def test_rss_reader_goes_back_a_view_at_a_time(
    ios: NavigationItem,
    app: toga.App,
    launcher: toga.Widget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = load("contrib/claude/rss reader.py")
    item = SimpleNamespace(title="A post", subtitle="today", html="", link="")
    monkeypatch.setattr(reader, "fetch_feed", lambda url: [item])
    reader.startup_into(app)
    window = app.main_window
    url_view = window.content
    assert buttons(url_view) == {"Load feed"}
    load_button = next(c for c in url_view.children if isinstance(c, toga.Button))
    load_button._impl.simulate_press()
    wait_for(app, lambda: window.content is not url_view)
    list_view = window.content
    assert not buttons(list_view) & BACKS
    detailed = list_view.children[0]
    detailed._impl.simulate_selection(0)  # shows the item
    assert window.content is not list_view
    _ios_back.tapped()  # the item: back to a new list of the items
    assert isinstance(window.content.children[0], toga.DetailedList)
    _ios_back.tapped()  # the list: back to the URL view
    assert buttons(window.content) == {"Load feed"}
    _ios_back.tapped()  # the URL view: back to the launcher
    assert window.content is launcher
    assert len(back._handlers) == 1


def test_nested_takeover_goes_back_a_level_at_a_time(
    ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    nested = load("takeover/nested_takeover.py")
    nested.show_level(app, 1)
    level1 = app.main_window.content
    assert buttons(level1) == {"Deeper"}
    nested.show_level(app, 2)
    assert buttons(app.main_window.content) == set()
    _ios_back.tapped()
    assert app.main_window.content is level1
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1


def test_two_tools_window_goes_back_with_the_bar(
    ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    gui = load("projects/two_tools/src/two_tools/gui.py")
    gui.take_over(app)
    assert buttons(app.main_window.content) == set()
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1


def test_safe_area_probe_goes_back_with_the_bar(
    ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    probe = load("hardware/safe_area_probe.py")
    probe.take_over(app, app.main_window)
    assert not buttons(app.main_window.content) & BACKS
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1
