"""A stand-in for toga_iOS's OptionContainer, for the ``ios_tabs`` tests."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace
from typing import Any

import pytest

from mypystub import ios_tabs


class Content:
    """A tab's root widget impl, counting the refreshes asked of it."""

    def __init__(self) -> None:
        self.refreshes = 0
        self.interface = self

    def refresh(self) -> None:
        self.refreshes += 1


def container(width: float, height: float) -> Any:
    """A tab's container: its size, its content, and its view controller."""
    return SimpleNamespace(
        width=width,
        height=height,
        content=Content(),
        controller=SimpleNamespace(extendedLayoutIncludesOpaqueBars=False),
    )


@pytest.fixture(name="toga_ios")
def toga_ios_fixture(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """A stand-in toga_iOS OptionContainer, adding a container per tab."""

    class OptionContainer:
        def __init__(self) -> None:
            self.sub_containers: list[Any] = []
            self.interface = SimpleNamespace(selected=0)
            self.interface.on_select = lambda: setattr(
                self.interface, "selected", self.interface.selected + 1
            )

        def add_option(self, index: int, text: str, widget: Any, icon: Any) -> None:
            tab = container(0, 0)
            if widget is not None:  # a real tab's content; else a counting one
                tab.content = widget
            self.sub_containers.insert(index, tab)

    module = types.ModuleType("toga_iOS.widgets.optioncontainer")
    module.OptionContainer = OptionContainer  # type: ignore[attr-defined]
    widgets = types.ModuleType("toga_iOS.widgets")
    widgets.optioncontainer = module  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_iOS", types.ModuleType("toga_iOS"))
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets", widgets)
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets.optioncontainer", module)
    monkeypatch.setattr(sys, "platform", "ios")
    monkeypatch.setattr(ios_tabs, "_registered", False)
    return module
