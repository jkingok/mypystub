"""macOS: the launcher's line-art list icons are drawn like the row's text (#269).

Toga's Cocoa DetailedList draws icons as they are, so the launcher registers
togax_jkingok's (``use_detailed_list``), which draws icons marked by
``tint_icon`` in the row's text colour. Here: which icons the launcher marks.
"""

import types
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

from togax_jkingok import _cocoa_detailedlist

from mypystub import ui
from tests.support_ui import ICONS

PNG = ICONS / "folder.png"


class Image:
    """toga.Image, with a stand-in for the NSImage it wraps on macOS."""

    def __init__(self, path: Path) -> None:
        self.path = path
        native = types.SimpleNamespace(ptr=types.SimpleNamespace(value=id(self)))
        self._impl: Any = types.SimpleNamespace(native=native)


@pytest.fixture
def macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ui.sys, "platform", "darwin")
    monkeypatch.setattr(ui.toga, "Image", Image)


@pytest.mark.usefixtures("macos")
def test_launcher_icons_are_marked() -> None:
    image = ui.Prototype.list_icon(PNG, tint=True)
    assert _cocoa_detailedlist.marked(image._impl.native)  # type: ignore[union-attr]


@pytest.mark.usefixtures("macos")
def test_a_prototypes_own_icon_keeps_its_colours() -> None:
    image = ui.Prototype.list_icon(PNG)
    assert not _cocoa_detailedlist.marked(image._impl.native)  # type: ignore[union-attr]
