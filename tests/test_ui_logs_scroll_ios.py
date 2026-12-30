"""iOS's text box reaches its end although UIKit only estimates its height."""

import sys
import types
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

from mypystub import text_scroll


class FakeTextView:
    """A UITextView whose estimated height is corrected by laying out."""

    def __init__(self, heights: list[float], offset: float, bottom: float = 0) -> None:
        self.heights = heights  # the height after each layout; the last is right
        self.contentSize = SimpleNamespace(height=heights[0])
        self.contentOffset = SimpleNamespace(x=0, y=offset)
        self.bounds = SimpleNamespace(size=SimpleNamespace(height=462))
        self.adjustedContentInset = SimpleNamespace(top=0, bottom=bottom)
        self.layoutManager = SimpleNamespace(allowsNonContiguousLayout=True)

    def layoutIfNeeded(self) -> None:
        # TextKit 1, measuring all of the text, before any height is used
        assert not self.layoutManager.allowsNonContiguousLayout
        self.contentSize = SimpleNamespace(height=self.heights[0])
        if len(self.heights) > 1:
            self.heights.pop(0)

    def setContentOffset(self, point: Any, animated: bool) -> None:
        assert not animated  # an animation wouldn't have moved it yet
        self.contentOffset = point


@pytest.fixture(autouse=True)
def on_ios(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend to be on iOS."""
    objc = types.ModuleType("rubicon.objc")
    objc.NSPoint = lambda x, y: SimpleNamespace(x=x, y=y)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "rubicon", types.ModuleType("rubicon"))
    monkeypatch.setitem(sys.modules, "rubicon.objc", objc)
    monkeypatch.setattr(sys, "platform", "ios")


def go_to_bottom(view: FakeTextView) -> None:
    """Scroll a text box around `view`."""
    box: Any = SimpleNamespace(_impl=SimpleNamespace(native=view))
    text_scroll.go_to_bottom(box)


def test_it_follows_the_end_as_the_height_is_corrected() -> None:
    """The reported numbers: the estimate shrinks once the end is laid out."""
    view = FakeTextView([25984, 25600, 25375], offset=23497.5)
    go_to_bottom(view)
    assert view.contentOffset.y == 25375 - 462


def test_it_comes_back_from_past_the_end() -> None:
    """Where Toga's own got stuck: scrolled past the text's real end."""
    view = FakeTextView([25984], offset=25935)
    go_to_bottom(view)
    assert view.contentOffset.y == 25984 - 462


def test_the_last_line_clears_a_bar_and_short_text_stays_put() -> None:
    under_a_bar = FakeTextView([1000], offset=0, bottom=50)
    go_to_bottom(under_a_bar)
    assert under_a_bar.contentOffset.y == 1000 + 50 - 462
    short = FakeTextView([100], offset=0)
    go_to_bottom(short)
    assert short.contentOffset.y == 0


def test_a_height_that_never_settles_doesnt_hang() -> None:
    view = FakeTextView([1000.0 + 10 * n for n in range(50)], offset=0)
    go_to_bottom(view)
    assert len(view.heights) == 50 - text_scroll.IOS_JUMPS


def test_scripts_boxes_keep_the_default_engine() -> None:
    """Nothing is registered: TextKit 1 is slow for text that grows by the line."""
    assert not text_scroll.use_text_scroll()
