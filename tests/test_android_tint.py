"""Android list icons are tinted with the theme's text colour.

The Android classes are replaced by stand-ins, so the wiring runs on desktop.
"""

from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from mypystub import android_tint

ON_SURFACE = 0xFFE6E0E9  # Material 3's dark-theme text colour


class TypedValue:
    def __init__(self) -> None:
        self.resourceId = 0
        self.data = 0


class Theme:
    def __init__(self, resource: int, data: int) -> None:
        self.resource, self.data = resource, data
        self.asked: list[int] = []

    def resolveAttribute(self, attr: int, value: TypedValue, _resolve: bool) -> bool:
        self.asked.append(attr)
        value.resourceId, value.data = self.resource, self.data
        return True


class StateList:
    def getDefaultColor(self) -> int:
        return ON_SURFACE


class Activity:
    def __init__(self, resource: int = 0, data: int = 0) -> None:
        self.theme = Theme(resource, data)

    def getTheme(self) -> Theme:
        return self.theme

    def getColorStateList(self, resource: int) -> StateList:
        assert resource == 42
        return StateList()


class FakeBitmap:
    Config = types.SimpleNamespace(ARGB_8888="argb")

    def __init__(self, width: int = 48, height: int = 32) -> None:
        self.width, self.height = width, height
        self.drawn: list[tuple[Any, Any]] = []

    def getWidth(self) -> int:
        return self.width

    def getHeight(self) -> int:
        return self.height

    @classmethod
    def createBitmap(cls, width: int, height: int, config: str) -> FakeBitmap:
        assert config == "argb"
        return cls(width, height)


class Canvas:
    def __init__(self, bitmap: FakeBitmap) -> None:
        self.bitmap = bitmap

    def drawBitmap(self, source: Any, _x: float, _y: float, paint: Any) -> None:
        self.bitmap.drawn.append((source, paint.filter))


class Paint:
    filter: Any = None

    def setColorFilter(self, color_filter: Any) -> None:
        self.filter = color_filter


@pytest.fixture(autouse=True)
def android(monkeypatch: pytest.MonkeyPatch) -> None:
    root = types.ModuleType("android")
    root.R = types.SimpleNamespace(  # type: ignore[attr-defined]
        attr=types.SimpleNamespace(textColorPrimary=7)
    )
    util = types.ModuleType("android.util")
    util.TypedValue = TypedValue  # type: ignore[attr-defined]
    graphics = types.ModuleType("android.graphics")
    graphics.Bitmap = FakeBitmap  # type: ignore[attr-defined]
    graphics.Canvas = Canvas  # type: ignore[attr-defined]
    graphics.Paint = Paint  # type: ignore[attr-defined]
    graphics.PorterDuff = types.SimpleNamespace(  # type: ignore[attr-defined]
        Mode=types.SimpleNamespace(SRC_IN="src_in")
    )
    graphics.PorterDuffColorFilter = lambda c, m: (c, m)  # type: ignore[attr-defined]
    for name, module in [
        ("android", root),
        ("android.util", util),
        ("android.graphics", graphics),
    ]:
        monkeypatch.setitem(sys.modules, name, module)


def test_the_text_colour_comes_from_the_themes_state_list() -> None:
    activity = Activity(resource=42)
    assert android_tint.text_color(activity) == ON_SURFACE
    assert activity.theme.asked == [7]


def test_a_plain_colour_attribute_is_used_as_it_is() -> None:
    assert android_tint.text_color(Activity(data=0xFF000000)) == 0xFF000000


def test_an_icon_is_redrawn_in_the_colour_keeping_its_shape() -> None:
    source = FakeBitmap(48, 32)
    out = android_tint.tinted(source, ON_SURFACE)
    assert (out.width, out.height) == (48, 32)
    assert out.drawn == [(source, (ON_SURFACE, "src_in"))]


def test_a_toga_image_gets_the_tinted_bitmap() -> None:
    source = FakeBitmap()
    image = types.SimpleNamespace(_impl=types.SimpleNamespace(native=source))
    android_tint.tint_image(image, Activity(resource=42))
    assert image._impl.native is not source
    assert image._impl.native.drawn == [(source, (ON_SURFACE, "src_in"))]


def test_an_icon_android_refuses_to_tint_is_left_alone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = FakeBitmap()
    image = types.SimpleNamespace(_impl=types.SimpleNamespace(native=source))

    class Broken(Activity):
        def getTheme(self) -> Theme:
            raise RuntimeError("no theme")

    android_tint.tint_image(image, Broken())
    assert image._impl.native is source
    assert "Couldn't tint" in caplog.text
