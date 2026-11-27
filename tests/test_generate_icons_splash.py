"""generate_icons.py renders Android's launch screen image as iOS's."""

from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image

ROOT = Path(__file__).parent.parent


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "generate_icons", ROOT / "generate_icons.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_colour_is_the_launch_screens() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    colour = config["tool"]["briefcase"]["app"]["mypystub"]["splash_background_color"]
    assert load_script().SPLASH_BACKGROUND_COLOR.lower() == colour.lower()


def test_android_gets_the_ios_splash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "assets").mkdir()
    Image.new("RGBA", (100, 50), "red").save(tmp_path / "assets" / "src_icon.png")
    monkeypatch.chdir(tmp_path)
    script = load_script()
    script.generate_all_icons()

    ios = Image.open(tmp_path / "assets/icons/ios/icon-640.png")
    android = Image.open(tmp_path / "assets/icons/android/icon-square-640.png")
    assert android.tobytes() == ios.tobytes()  # the same launch screen image
    assert android.getpixel((0, 0)) == (127, 127, 127)  # the colour, padded
    assert android.getpixel((320, 320)) == (255, 0, 0)  # the icon, centred
    for size in script.ANDROID_SPLASH_SIZES:
        image = Image.open(tmp_path / f"assets/icons/android/icon-square-{size}.png")
        assert image.size == (size, size)
