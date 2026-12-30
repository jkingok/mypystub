"""List row icons are Icons where the platform needs them (Windows, Linux).

Skipped where toga_dummy isn't installed, such as on device.
"""

from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui, ui_base
from tests.support_ui import ICONS

PNG = ICONS / "folder.png"


def row_icons(proto: ui.Prototype) -> list[object]:
    return [r.icon for r in proto.script_list.data if r.icon is not None]


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_desktop_lists_get_icons(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """Winforms needs an Icon's path; an Image has none."""
    monkeypatch.setattr(ui.sys, "platform", platform)
    if not PNG.exists():
        pytest.skip("icon files not added")
    proto.reload_menu(proto.script_list)
    icons = row_icons(proto)
    assert icons and all(isinstance(i, toga.Icon) for i in icons)


@pytest.mark.parametrize("platform", ["ios", "android", "darwin"])
def test_apple_and_android_draw_an_images_picture(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """iOS, Android and macOS load an Image (any format, and tintable) ..."""
    monkeypatch.setattr(ui.sys, "platform", platform)
    monkeypatch.setattr(ui_base.detailed_list, "tint_icon", lambda image: image)
    icon = proto.list_icon(PNG, tint=True)
    # ... and hand it over as an Icon, the only kind DetailedList shows (#4963)
    assert isinstance(icon, ui_base.ImageIcon)
    assert isinstance(icon, toga.Icon)
    assert isinstance(icon.image, toga.Image)
    assert icon._impl.native is icon.image._impl.native


@pytest.mark.parametrize("platform", ["win32", "ios", "android"])
def test_the_list_shows_every_rows_icon(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """Toga's DetailedList leaves out a row icon that isn't a toga.Icon."""
    monkeypatch.setattr(ui.sys, "platform", platform)
    monkeypatch.setattr(ui_base.detailed_list, "tint_icon", lambda image: image)
    if not PNG.exists():
        pytest.skip("icon files not added")
    proto.reload_menu(proto.script_list)
    rows = [r for r in proto.script_list.data if r.icon is not None]
    assert rows
    assert all(proto.script_list._icon(r) is r.icon for r in rows)


def test_image_icons_are_equal_only_to_themselves() -> None:
    a = ui_base.ImageIcon(toga.Image(PNG))
    b = ui_base.ImageIcon(toga.Image(PNG))
    same = a
    assert a == same
    assert a != b
    assert len({a, b}) == 2


def test_a_prototypes_own_icon_is_an_icon_in_the_row_and_an_image_as_splash(
    proto: ui.Prototype, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ui.sys, "platform", "win32")
    (docs / "pic.png").write_bytes(PNG.read_bytes())
    (docs / "iconic.py").write_text(
        "# /// script\n# [tool.stub_launcher]\n# icon = 'pic.png'\n# ///\n"
    )
    proto.reload_menu(proto.script_list)
    (row,) = [r for r in proto.script_list.data if r.title == "iconic"]
    assert isinstance(row.icon, toga.Icon)
    assert isinstance(row.splash, toga.Image)
