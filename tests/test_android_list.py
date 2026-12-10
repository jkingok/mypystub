"""A long press on an Android list row shows the actions without selecting it.

``toga_android`` and Chaquopy's ``java`` are replaced by stand-ins, so the
registered DetailedList runs on desktop.
"""

from __future__ import annotations

import sys
import types
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any, ClassVar

import pytest

from mypystub import android_list
from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)


@dataclass
class Action:
    """Toga's Action: a name, its handler and whether it is enabled."""

    name: str
    handler: Callable[..., None]
    enabled: bool


class Builder:
    """MaterialAlertDialogBuilder, recording what it was asked to show."""

    shown: ClassVar[list[tuple[list[str], Any]]] = []

    def __init__(self, activity: Any) -> None:
        self.activity = activity

    def setItems(self, names: list[str], listener: Any) -> Builder:
        self.names, self.listener = names, listener
        return self

    def show(self) -> None:
        Builder.shown.append((self.names, self.listener))


class Interface:
    """The toga.DetailedList: its actions and rows, counting on_select calls."""

    _primary_action = "Info"
    _secondary_action = "Setup"
    data: ClassVar[list[str]] = ["row 0", "row 1"]

    def __init__(self) -> None:
        self.selected = 0

    def on_select(self) -> None:
        self.selected += 1

    def on_primary_action(self, **kwargs: Any) -> None:
        pass

    def on_secondary_action(self, **kwargs: Any) -> None:
        pass


class Row:
    """A row's view, remembering its long-click listener."""

    listener: Any = None

    def setOnLongClickListener(self, listener: Any) -> None:
        self.listener = listener


class TogaDetailedList:
    """Toga's Android DetailedList: one row view per row, selecting on long press."""

    _primary_action_enabled = True
    _secondary_action_enabled = True
    _native_activity = "activity"

    def __init__(self, interface: Interface) -> None:
        self.interface = interface
        self.rows: list[Row] = []
        self.selection: int | None = None

    def _make_row(self, container: Any, i: int, row: Any) -> None:
        self.rows.append(Row())
        self.rows[-1].listener = "Toga's"

    def _get_row(self, index: int) -> Row:
        return self.rows[index]

    def _set_selection(self, index: int) -> None:
        self.selection = index


@pytest.fixture
def toga_module(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """Stand-ins for ``toga_android.widgets.detailedlist``, ``java`` and ``android``."""
    module = types.ModuleType("toga_android.widgets.detailedlist")
    module.DetailedList = TogaDetailedList  # type: ignore[attr-defined]
    module.DetailedListActionListener = lambda actions, row: (actions, row)  # type: ignore[attr-defined]
    module.Action = Action  # type: ignore[attr-defined]
    module.MaterialAlertDialogBuilder = Builder  # type: ignore[attr-defined]
    module.suppress_reference_error = nullcontext  # type: ignore[attr-defined]
    view = types.ModuleType("android.view")
    view.View = types.SimpleNamespace(OnLongClickListener="OnLongClickListener")  # type: ignore[attr-defined]
    java = types.ModuleType("java")
    java.dynamic_proxy = lambda interface: object  # type: ignore[attr-defined]
    for name, value in {
        "toga_android": types.ModuleType("toga_android"),
        "toga_android.widgets": types.ModuleType("toga_android.widgets"),
        "toga_android.widgets.detailedlist": module,
        "android": types.ModuleType("android"),
        "android.view": view,
        "java": java,
    }.items():
        monkeypatch.setitem(sys.modules, name, value)
    monkeypatch.setattr(sys, "platform", "android")
    monkeypatch.setattr(android_list, "_registered", False)
    Builder.shown.clear()
    return module


@pytest.fixture
def made(toga_module: types.ModuleType, factory: Factory) -> Any:
    """A list from the registered class, with two rows made."""
    assert android_list.register() is True
    impl = factory.registered["DetailedList"](Interface())
    impl._make_row(None, 0, "row 0")
    impl._make_row(None, 1, "row 1")
    return impl


def test_the_class_is_registered_with_the_decorator(
    toga_module: types.ModuleType, factory: Factory
) -> None:
    assert android_list.register() is True
    assert issubclass(factory.registered["DetailedList"], TogaDetailedList)
    assert android_list.register() is True  # again: already in place
    assert len(factory.registered) == 1


def test_a_long_press_shows_the_actions_without_selecting(made: Any) -> None:
    listener = made._get_row(1).listener
    assert listener.onLongClick(None) is True
    assert made.interface.selected == 0  # the row was not selected, so nothing ran
    assert made.selection is None
    ((names, (_actions, row)),) = Builder.shown
    assert names == ["Info", "Setup"]
    assert row == "row 1"


def test_disabled_actions_are_left_out(made: Any) -> None:
    made._secondary_action_enabled = False
    made._get_row(0).listener.onLongClick(None)
    assert Builder.shown[0][0] == ["Info"]


def test_no_actions_shows_no_dialog_but_still_does_not_select(made: Any) -> None:
    made._primary_action_enabled = made._secondary_action_enabled = False
    made._get_row(0).listener.onLongClick(None)
    assert Builder.shown == []
    assert made.interface.selected == 0


def test_not_once_toga_has_loaded_its_own(
    toga_module: types.ModuleType, factory: Factory
) -> None:
    factory.DetailedList = object  # type: ignore[attr-defined]
    assert android_list.register() is False
    assert factory.registered == {}


def test_a_changed_toga_is_left_alone(
    toga_module: types.ModuleType, factory: Factory, caplog: pytest.LogCaptureFixture
) -> None:
    del toga_module.DetailedListActionListener  # type: ignore[attr-defined]
    assert android_list.register() is False
    assert factory.registered == {}
    assert "still selects" in caplog.text


def test_without_material_dialogs_it_says_so(
    toga_module: types.ModuleType, factory: Factory, caplog: pytest.LogCaptureFixture
) -> None:
    toga_module.MaterialAlertDialogBuilder = None  # type: ignore[attr-defined]
    assert android_list.register() is False
    assert factory.registered == {}
    assert "still selects" in caplog.text


def test_without_toga_android_it_says_so(
    toga_module: types.ModuleType,
    factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setitem(sys.modules, "toga_android.widgets", None)  # import fails
    assert android_list.register() is False
    assert "still selects" in caplog.text


@pytest.mark.parametrize("platform", ["ios", "darwin", "linux", "win32"])
def test_only_on_android(
    monkeypatch: pytest.MonkeyPatch, factory: Factory, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert android_list.register() is False
    assert factory.registered == {}
