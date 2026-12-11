"""Blog Master and Media Hub hand the window back to MyPyStub.

Inside the launcher, the way out is the platform's Back (the iOS bar's ‹,
Android's Back) where there is one, else an Exit button on the Setup tab. Both
apps build their layout before pushing the launcher's screen, so whether they
are inside a host is decided before that push. Skipped where toga_dummy isn't
installed, such as on device.
"""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack
from togax_jkingok import _ios_back, back

CONTRIB = Path(ui.__file__).parent / "resources" / "examples" / "contrib" / "jkingok"
APPS = ["blog_master", "media_hub"]


def load(name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The app's ``app`` module, imported afresh, with its data in tmp_path."""
    monkeypatch.syspath_prepend(str(CONTRIB / name / "src"))
    for module in [m for m in sys.modules if m.split(".")[0] == name]:
        monkeypatch.delitem(sys.modules, module)
    module = importlib.import_module(f"{name}.app")
    real = toga.App.app.paths

    class Paths:
        """The app's paths, but its data and config in tmp_path."""

        data = config = tmp_path

        def __getattr__(self, name: str) -> Path:
            return getattr(real, name)

    monkeypatch.setattr(toga.App, "paths", property(lambda self: Paths()))
    return module


@pytest.fixture(params=APPS)
def example(
    request: pytest.FixtureRequest,
    proto: ui.Prototype,  # made first, with the app's own paths
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> ModuleType:
    """Each app's ``app`` module in turn."""
    return load(request.param, tmp_path, monkeypatch)


def buttons(root: toga.Widget) -> list[str]:
    """The text of every button shown under `root`, in every tab."""
    if root.style.visibility == "hidden":
        return []
    found = [str(root.text)] if isinstance(root, toga.Button) else []
    for child in getattr(root, "children", None) or []:
        found += buttons(child)
    for tab in getattr(root, "content", None) or []:
        found += buttons(tab.content)
    return found


def test_on_desktop_setup_has_exit_that_hands_back(
    example: ModuleType,
    proto: ui.Prototype,
    app: toga.App,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    fresh_stack(proto)
    launcher = app.main_window.content
    example.MyApp.startup_into(app)
    assert app.main_window.content is not launcher
    assert "Exit" in buttons(app.main_window.content)
    example.state.proto.on_done_callback(None)
    assert app.main_window.content is launcher


def test_on_ios_back_is_the_bar_and_exit_is_left_out(
    example: ModuleType,
    proto: ui.Prototype,
    app: toga.App,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fresh(monkeypatch)
    proto._back_added = False
    bar = NavigationItem()
    as_ios(monkeypatch, fake_window(bar))
    fresh_stack(proto)
    proto.apply_back()
    launcher = app.main_window.content
    example.MyApp.startup_into(app)
    assert "Exit" not in buttons(app.main_window.content)
    assert bar.leftBarButtonItem is not None  # the app's Back, over the launcher's
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again


def test_standalone_has_no_exit(
    example: ModuleType, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its own app, with nothing under it: nowhere to exit to."""
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    window = toga.Window()  # empty, as a new app's main window is
    host = type("Host", (), {"main_window": window, "formal_name": "X"})()
    host.paths = app.paths  # pyright: ignore[reportAttributeAccessIssue]
    host.loop = app.loop  # pyright: ignore[reportAttributeAccessIssue]
    host.widgets = app.widgets  # pyright: ignore[reportAttributeAccessIssue]
    example.MyApp.startup_into(host)
    assert "Exit" not in buttons(window.content)
    assert not getattr(window, "content_stack", [])
    window.content = toga.Box()  # frees the app's widget ids for later tests
    window.close()


def test_media_hub_back_leaves_an_editor_first(
    proto: ui.Prototype,
    app: toga.App,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Back from an item's editor goes to the list, and only then out."""
    example = load("media_hub", tmp_path, monkeypatch)
    fresh(monkeypatch)
    proto._back_added = False
    as_ios(monkeypatch, fake_window(NavigationItem()))
    fresh_stack(proto)
    proto.apply_back()
    launcher = app.main_window.content
    example.MyApp.startup_into(app)
    tabs = app.main_window.content
    stack = tabs.content[0].content  # the List tab's StackContainer
    stack.push(toga.Label("An item's editor"))
    _ios_back.tapped()
    assert app.main_window.content is tabs
    assert not stack.stack
    _ios_back.tapped()
    assert app.main_window.content is launcher
