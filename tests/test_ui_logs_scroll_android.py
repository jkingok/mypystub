"""Android's text box scrolls to its end even when the cursor is already there."""

import sys
import types
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import text_scroll


class FakeEditText:
    """An EditText: a cursor that moves, and a view that scrolls when told to."""

    def __init__(self, length: int) -> None:
        self._length = length
        self.cursor = 0
        self.shown = 0

    def length(self) -> int:
        return self._length

    def setSelection(self, index: int) -> None:
        if index != self.cursor:  # Android scrolls only to a cursor that moved
            self.cursor = self.shown = index

    def bringPointIntoView(self, index: int) -> bool:
        self.shown = index
        return True


class TogaInput:
    """Toga's Android MultilineTextInput, as far as scrolling goes."""

    def __init__(self) -> None:
        self.native = FakeEditText(100)

    def scroll_to_bottom(self) -> None:
        self.native.setSelection(self.native.length())

    def scroll_to_top(self) -> None:
        self.native.setSelection(0)


@pytest.fixture
def registered(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Pretend to be on Android; what gets registered with Toga."""
    module = types.ModuleType("toga_android.widgets.multilinetextinput")
    module.MultilineTextInput = TogaInput  # type: ignore[attr-defined]
    widgets = types.ModuleType("toga_android.widgets")
    widgets.multilinetextinput = module  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_android", types.ModuleType("toga_android"))
    monkeypatch.setitem(sys.modules, "toga_android.widgets", widgets)
    monkeypatch.setitem(sys.modules, module.__name__, module)
    found: dict[str, Any] = {}
    monkeypatch.setattr(
        toga, "register_impl", lambda name: lambda cls: found.setdefault(name, cls)
    )
    monkeypatch.setattr(sys, "platform", "android")
    monkeypatch.setattr(text_scroll, "_registered", False)
    return found


def test_it_scrolls_again_after_the_text_is_dragged(registered: dict[str, Any]) -> None:
    """The reported bug: the cursor is at the end, and the view isn't."""
    assert text_scroll.use_text_scroll()
    impl = registered["MultilineTextInput"]()
    impl.scroll_to_bottom()
    impl.native.shown = 40  # dragged up: the cursor stays at the end
    impl.scroll_to_bottom()
    assert impl.native.shown == 100
    impl.scroll_to_top()
    impl.native.shown = 40
    impl.scroll_to_top()
    assert impl.native.shown == 0


def test_nothing_is_registered_off_android(
    registered: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    assert not text_scroll.use_text_scroll()
    assert registered == {}
