"""macOS: the launcher's line-art list icons are drawn like the row's text (#269).

Toga's Cocoa DetailedList draws icons as they are, so the launcher registers
one (cocoa_tint) that draws marked icons in the row's text colour. The cell
itself needs AppKit; here the marking and the registration rules are checked.
"""

import types
from pathlib import Path
from typing import Any

import pytest
import toga

pytest.importorskip("toga_dummy")

from mypystub import cocoa_tint, ui
from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)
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
    monkeypatch.setattr(cocoa_tint, "_registered", False)


@pytest.mark.usefixtures("macos")
def test_launcher_icons_are_marked() -> None:
    image = ui.Prototype.list_icon(PNG, tint=True)
    assert cocoa_tint.marked(image._impl.native)  # type: ignore[union-attr]


@pytest.mark.usefixtures("macos")
def test_a_prototypes_own_icon_keeps_its_colours() -> None:
    image = ui.Prototype.list_icon(PNG)
    assert not cocoa_tint.marked(image._impl.native)  # type: ignore[union-attr]


def test_no_icon_is_not_marked() -> None:
    assert not cocoa_tint.marked(None)


@pytest.mark.usefixtures("macos")
def test_the_list_is_registered_with_toga(
    monkeypatch: pytest.MonkeyPatch, factory: Factory
) -> None:
    @toga.register_impl("DetailedList")
    class TintingDetailedList:
        pass

    factory.registered.clear()  # registering is what make_implementation does
    monkeypatch.setattr(
        cocoa_tint,
        "make_implementation",
        lambda: toga.register_impl("DetailedList")(TintingDetailedList),
    )
    assert cocoa_tint.register()
    assert factory.registered == {"DetailedList": TintingDetailedList}


@pytest.mark.usefixtures("macos")
def test_not_once_toga_has_loaded_its_own(
    monkeypatch: pytest.MonkeyPatch, factory: Factory
) -> None:
    """Registering late would only reach later lists, with Toga's warning."""
    monkeypatch.setattr(cocoa_tint, "make_implementation", lambda: pytest.fail())
    factory.DetailedList = object  # type: ignore[attr-defined]
    assert not cocoa_tint.register()
    assert factory.registered == {}


@pytest.mark.usefixtures("macos")
def test_an_unexpected_toga_is_left_alone(
    monkeypatch: pytest.MonkeyPatch,
    factory: Factory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def missing() -> type:
        raise AttributeError("no TogaDetailedCell")

    monkeypatch.setattr(cocoa_tint, "make_implementation", missing)
    assert not cocoa_tint.register()
    assert "List icons not tinted" in caplog.text


@pytest.mark.parametrize("platform", ["ios", "android", "linux", "win32"])
def test_only_on_macos(
    monkeypatch: pytest.MonkeyPatch, factory: Factory, platform: str
) -> None:
    monkeypatch.setattr(ui.sys, "platform", platform)
    assert not cocoa_tint.register()
    assert factory.registered == {}


@pytest.mark.usefixtures("macos")
def test_a_second_launcher_keeps_the_registration(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Registered once per process; asking again doesn't warn."""
    monkeypatch.setattr(cocoa_tint, "_registered", True)
    assert cocoa_tint.register()
    assert "not tinted" not in caplog.text
