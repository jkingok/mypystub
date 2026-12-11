"""The launcher's tabs are laid out again when UIKit sizes them (iPadOS 26).

The OptionContainer subclass needs toga_iOS, so a stand-in for it is used here.
"""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace

import pytest

from mypystub import ios_tabs
from mypystub.ios_tabs import resized
from tests import support_ui  # noqa: F401 (selects the dummy backend)
from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)
from tests.support_ios_tabs import container, toga_ios_fixture  # noqa: F401 (fixture)


def test_a_new_size_refreshes_the_tab() -> None:
    tab = container(820, 1030)
    resized(tab, None)
    assert tab.content.refreshes == 1


def test_the_same_size_again_does_nothing() -> None:
    """UIKit lays the view out often; only a change of size is worth a layout."""
    tab = container(820, 1030)
    resized(tab, None)
    resized(tab, None)
    assert tab.content.refreshes == 1
    tab.width, tab.height = 1180, 670  # rotated
    resized(tab, None)
    assert tab.content.refreshes == 2


def test_on_shown_is_called_when_the_tab_first_has_a_size() -> None:
    """A tab selected at 0 by 0 is shown once it has a size, and only then."""
    shown: list[bool] = []
    tab = container(0, 0)
    resized(tab, lambda: shown.append(True))
    assert shown == []
    tab.width, tab.height = 820, 1030
    resized(tab, lambda: shown.append(True))
    assert shown == [True]
    tab.width, tab.height = 1180, 670  # a rotation isn't a first showing
    resized(tab, lambda: shown.append(True))
    assert shown == [True]


def test_a_tab_without_content_is_left_alone() -> None:
    tab = SimpleNamespace(width=820, height=1030, content=None)
    resized(tab, lambda: pytest.fail("not shown"))


def test_each_tab_follows_its_own_size(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    assert ios_tabs.register()
    impl = factory.registered["OptionContainer"]()
    impl.add_option(0, "List", None, None)
    impl.add_option(1, "Logs", None, None)
    first, second = impl.sub_containers
    first.width, first.height = 820, 1030
    first.on_native_layout(first)
    assert first.content.refreshes == 1 and second.content.refreshes == 0
    assert impl.interface.selected == 1  # shown: selected again


def test_not_once_toga_has_loaded_its_own(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    factory.OptionContainer = object  # type: ignore[attr-defined]
    assert not ios_tabs.register()
    assert factory.registered == {}


@pytest.mark.parametrize("platform", ["android", "darwin", "linux", "win32"])
def test_only_on_ios(
    monkeypatch: pytest.MonkeyPatch, factory: Factory, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert not ios_tabs.register()
    assert factory.registered == {}


def test_without_toga_ios_it_says_so(
    toga_ios: types.ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    factory: Factory,
) -> None:
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets", None)  # import fails
    assert not ios_tabs.register()
    assert "stay blank" in caplog.text and factory.registered == {}
