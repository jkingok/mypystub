"""Android: Toga remembers a widget's whole text colour state list.

``toga_android`` is replaced by a stand-in, so the patch runs on desktop.
"""

from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from mypystub import android_text_color


class StateList:
    """android.content.res.ColorStateList: enabled and disabled colours."""


class Native:
    states = StateList()

    def getTextColors(self) -> StateList:
        return self.states

    def getCurrentTextColor(self) -> int:
        return 0xFFFFFFFF

    def getTextSize(self) -> float:
        return 14.0

    def getTypeface(self) -> str:
        return "sans"


@pytest.fixture
def label(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """A stand-in for toga_android.widgets.label, with Toga's original method."""

    class TextViewWidget:
        native: Any

        def cache_textview_defaults(self) -> None:
            self._default_text_color = self.native.getCurrentTextColor()

    module = types.ModuleType("toga_android.widgets.label")
    module.TextViewWidget = TextViewWidget  # type: ignore[attr-defined]
    widgets = types.ModuleType("toga_android.widgets")
    widgets.label = module  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_android", types.ModuleType("toga_android"))
    monkeypatch.setitem(sys.modules, "toga_android.widgets", widgets)
    monkeypatch.setitem(sys.modules, "toga_android.widgets.label", module)
    monkeypatch.setattr(android_text_color, "_installed", False)
    return module


def test_the_whole_state_list_is_remembered(label: Any) -> None:
    assert android_text_color.install()
    widget = label.TextViewWidget()
    widget.native = Native()
    widget.cache_textview_defaults()
    assert widget._default_text_color is Native.states
    assert widget._default_text_size == 14.0
    assert widget._default_typeface == "sans"


def test_installing_twice_is_harmless(label: Any) -> None:
    assert android_text_color.install()
    assert android_text_color.install()


def test_an_unexpected_toga_is_left_alone(
    label: Any, caplog: pytest.LogCaptureFixture
) -> None:
    del label.TextViewWidget.cache_textview_defaults
    assert not android_text_color.install()
    assert "Disabled buttons keep" in caplog.text
