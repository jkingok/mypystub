"""SafeArea on a small phone in landscape with the keyboard up (#305)."""

from __future__ import annotations

import pytest
import toga

from tests import support_ui  # noqa: F401 (selects the dummy backend)
from togax_jkingok import OrientationBox
from togax_jkingok.safe_area import (
    NO_INSETS,
    insets_for,
    visible_height,
)

# iPhone 13 mini in landscape: a tab's box under the 104-point title, the
# window 812 by 375 points, the keyboard leaving 40 points of the box clear
MINI = (0.0, 104.0, 812.0, 271.0, 812.0, 375.0)


def test_padding_comes_from_the_part_of_the_box_on_screen() -> None:
    """Toga makes a box taller than its space when its content can't fit.

    Padding from that taller height made it taller again, 15 points a pass,
    without end; the visible height doesn't move, so neither does the padding.
    """
    paddings = []
    height = 271.0
    for _ in range(5):
        frame = (*MINI[:3], height, *MINI[4:])
        bottom = insets_for(NO_INSETS, visible_height(height, frame), 40).bottom
        paddings.append(bottom)
        height = bottom + 55  # the content's minimum: the box grows to fit it
    assert paddings == [231] * 5


def test_a_box_inside_the_window_keeps_its_height() -> None:
    assert visible_height(271, MINI) == 271
    assert visible_height(500, ()) == 500  # no frame: as before


def test_a_question_keeps_its_own_size_beside_its_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(toga.App, "app", None)  # direction changes at once
    label = toga.Label("Who are you?")
    field = toga.TextInput(flex=1)
    box = OrientationBox(label, field, equal=False)
    assert label.style.flex == 0 and field.style.flex == 1
    box.update_orientation(812, 271)  # landscape
    assert not box.portrait
    box.update_orientation(375, 600)
    assert box.portrait


def test_equal_shares_are_still_the_default() -> None:
    first, second = toga.Box(), toga.Box()
    OrientationBox(first, second)
    assert first.style.flex == second.style.flex == 1
