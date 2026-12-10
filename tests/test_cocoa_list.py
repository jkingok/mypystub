"""A right-click on a macOS list row shows the actions without selecting it.

The Objective-C subclass itself needs Cocoa, so it is checked on a Mac (see the
PR); these tests cover what decides the menu and when Toga's list is unexpected.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Any

import pytest

from mypystub import cocoa_list


def impl(primary: bool, secondary: bool) -> Any:
    interface = SimpleNamespace(_primary_action="Info", _secondary_action="Setup")
    return SimpleNamespace(
        interface=interface,
        primary_action_enabled=primary,
        secondary_action_enabled=secondary,
    )


def test_the_menu_has_the_enabled_actions_in_order() -> None:
    assert cocoa_list.menu_titles(impl(True, True)) == [
        ("Info", "primaryActionOnRow:"),
        ("Setup", "secondaryActionOnRow:"),
    ]
    assert cocoa_list.menu_titles(impl(False, True)) == [
        ("Setup", "secondaryActionOnRow:")
    ]
    assert cocoa_list.menu_titles(impl(False, False)) == []


def detailedlist(responds: bool) -> Any:
    """A stand-in ``toga_cocoa.widgets.detailedlist``."""
    return SimpleNamespace(
        TogaList=SimpleNamespace(instancesRespondToSelector=lambda selector: responds),
        NSMenu=object(),
    )


def test_an_unexpected_toga_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without Toga's action selectors the menu couldn't work, so no class."""
    monkeypatch.setitem(
        sys.modules,
        "rubicon.objc",
        SimpleNamespace(SEL=lambda name: name, objc_method=lambda f: f),
    )
    with pytest.raises(AttributeError, match="primaryActionOnRow:"):
        cocoa_list.make_list_class(detailedlist(responds=False))
    module = detailedlist(responds=True)
    del module.NSMenu
    with pytest.raises(AttributeError):
        cocoa_list.make_list_class(module)
