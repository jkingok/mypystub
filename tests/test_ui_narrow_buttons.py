"""The Logs tab's five buttons fit across an Android phone."""

import sys
from types import SimpleNamespace
from typing import Any

import pytest

from mypystub import ui_helpers


class FakeNative:
    """A MaterialButton's width: its text and padding, or its minimums."""

    def __init__(self) -> None:
        self.min_text = self.min_view = 264  # 88 dp at density 3
        self.padding = (72, 18, 72, 18)

    def setMinWidth(self, width: int) -> None:
        self.min_text = width

    def setMinimumWidth(self, width: int) -> None:
        self.min_view = width

    def getResources(self) -> Any:
        return SimpleNamespace(
            getDisplayMetrics=lambda: SimpleNamespace(density=3.0),
        )

    def getPaddingTop(self) -> int:
        return self.padding[1]

    def getPaddingBottom(self) -> int:
        return self.padding[3]

    def setPadding(self, *padding: int) -> None:
        self.padding = padding

    def width(self) -> int:
        text = 66  # a 22 sp symbol
        return max(self.min_text, self.min_view, text + 2 * self.padding[0])


def fake_row(count: int) -> tuple[Any, list[int]]:
    """A row of buttons, and the width each had when it was last measured."""
    measured: list[int] = []

    def button() -> SimpleNamespace:
        native = FakeNative()
        return SimpleNamespace(
            _impl=SimpleNamespace(native=native),
            refresh=lambda: measured.append(native.width()),
        )

    return SimpleNamespace(children=[button() for _ in range(count)]), measured


def test_five_buttons_fit_a_small_android_phone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "android")
    row, measured = fake_row(5)
    assert ui_helpers.narrow_buttons(row) is row
    assert len(measured) == 5 and sum(measured) <= 360 * 3
    assert row.children[0]._impl.native.padding == (24, 18, 24, 18)


def test_other_platforms_are_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "ios")
    row, measured = fake_row(5)
    assert ui_helpers.narrow_buttons(row) is row
    assert measured == [] and row.children[0]._impl.native.min_view == 264
