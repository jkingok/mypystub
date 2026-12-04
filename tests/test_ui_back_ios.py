"""The launcher's Back on iOS: the navigation bar's button (ui_back).

Shown while :meth:`can_go_back` is true, and a tap does :meth:`handle_back`.
With a stand-in bar (tests/support_back_ios.py). Skipped where toga_dummy isn't
installed, such as on device.
"""

from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack, run
from togax_jkingok import _ios_back


@pytest.fixture
def bar(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> NavigationItem:
    """The main window's navigation bar, as on iOS."""
    fresh(monkeypatch)
    proto._back_added = False  # added to the list fresh() replaced
    item = NavigationItem()
    as_ios(monkeypatch, fake_window(item))
    return item


def settle(app: toga.App) -> None:
    run(app, __import__("asyncio").sleep(0.01))


def test_hidden_at_the_root(proto: ui.Prototype, bar: NavigationItem) -> None:
    proto.tab_history[:] = ["List"]
    proto.show_category(None)
    proto.tabs.current_tab = "List"
    proto.apply_back()
    assert bar.leftBarButtonItem is None


def test_shown_in_a_folder_and_a_tap_goes_up(
    proto: ui.Prototype, bar: NavigationItem
) -> None:
    proto.tab_history[:] = ["List"]
    proto.tabs.current_tab = "List"
    proto.subfolder = Path("a/b")
    proto.apply_back()
    assert bar.leftBarButtonItem is not None
    _ios_back.tapped()
    assert proto.subfolder == Path("a")


def test_a_screen_shows_it_and_a_tap_pops_it(
    proto: ui.Prototype, app: toga.App, bar: NavigationItem
) -> None:
    fresh_stack(proto)
    proto.tab_history[:] = ["List"]
    proto.show_category(None)
    proto.tabs.current_tab = "List"
    proto.apply_back()
    assert bar.leftBarButtonItem is None
    proto.push_screen("Info", toga.Box())
    settle(app)
    assert bar.leftBarButtonItem is not None
    _ios_back.tapped()
    settle(app)
    assert app.main_window.content is proto.tabs
    assert bar.leftBarButtonItem is None


def test_a_prototypes_takeover_hides_it(
    proto: ui.Prototype, app: toga.App, bar: NavigationItem
) -> None:
    fresh_stack(proto)
    proto.subfolder = Path("a")
    proto.apply_back()
    assert bar.leftBarButtonItem is not None
    stack = proto.content_stack()
    mw = app.main_window
    stack.append((mw.title, mw.content))
    mw.content = toga.Box()
    settle(app)
    assert bar.leftBarButtonItem is None
    mw.title, mw.content = stack.pop()
