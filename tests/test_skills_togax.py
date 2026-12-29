"""The skills teach togax_jkingok, and their screens use the platform's Back.

The screens (both of the script skill's examples, and the project template's
``app.py``, which the app skill points to) are run with the stand-in iOS bar
from tests/support_back_ios.py, and as on a desktop. Skipped where toga_dummy
isn't installed, such as on device.
"""

import re
import textwrap
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga
import togax_jkingok
from togax_jkingok import _ios_back, back

from mypystub import new_items, ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack

ROOT = Path(__file__).parent.parent
SCRIPT = (ROOT / "skills/mypystub-script/SKILL.md").read_text(encoding="utf-8")
APP = (ROOT / "skills/mypystub-app/SKILL.md").read_text(encoding="utf-8")
TEMPLATE = new_items.PROJECT_TEMPLATE
SCREENS = {
    **{
        name: textwrap.dedent(code)
        for name, code in zip(
            ("script-toga", "script-webview"),
            re.findall(r"```python\n(.*?)```", SCRIPT, re.DOTALL)[1:],
            strict=True,
        )
    },
    "template": (TEMPLATE / "src/app_template/app.py").read_text(encoding="utf-8"),
}
TAG = re.compile(r"togax-jkingok@(v[\d.]+\d)")


def build_of(name: str) -> Callable[[toga.App], None]:
    """The screen's ``build``, from its code run afresh."""
    module: dict[str, Any] = {"__name__": "screen"}
    exec(compile(SCREENS[name], name, "exec"), module)  # noqa: S102
    return module["build"]


def back_buttons(root: Any) -> list[toga.Button]:
    """Every Back button under `root`."""
    found = [root] if isinstance(root, toga.Button) and "Back" in root.text else []
    for child in getattr(root, "children", None) or []:
        found += back_buttons(child)
    return found


def table(skill: str) -> str:
    """The skill's table of what togax_jkingok has."""
    return skill[skill.index("| Use | For |") :].split("\n\n", 1)[0]


@pytest.mark.parametrize("name", SCREENS)
def test_on_ios_back_is_the_bars(
    name: str, proto: ui.Prototype, app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh(monkeypatch)
    proto._back_added = False
    bar = NavigationItem()
    as_ios(monkeypatch, fake_window(bar))
    fresh_stack(proto)
    proto.apply_back()
    launcher = app.main_window.content
    build_of(name)(app)
    assert app.main_window.content is not launcher
    assert back_buttons(app.main_window.content) == []
    assert bar.leftBarButtonItem is not None
    _ios_back.tapped()
    assert app.main_window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again


@pytest.mark.parametrize("name", SCREENS)
def test_on_a_desktop_back_is_a_button(
    name: str, proto: ui.Prototype, app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    fresh_stack(proto)
    launcher = app.main_window.content
    build_of(name)(app)
    (button,) = back_buttons(app.main_window.content)
    button._impl.simulate_press()
    assert app.main_window.content is launcher


@pytest.mark.parametrize("name", SCREENS)
def test_with_nothing_to_go_back_to_there_is_no_back(
    name: str, app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh(monkeypatch)
    monkeypatch.setattr(back, "PLATFORM", "ios")
    monkeypatch.delattr(app.main_window, "content_stack", raising=False)
    build_of(name)(app)
    assert back_buttons(app.main_window.content) == []
    assert back._handlers == []


@pytest.mark.parametrize("skill", [SCRIPT, APP], ids=["script", "app"])
def test_the_skills_name_everything_togax_has(skill: str) -> None:
    """So a togax_jkingok release with something new needs the skills updated."""
    named = set(re.findall(r"`(\w+)`", table(skill)))
    assert set(togax_jkingok.__all__) - named == set()
    assert table(skill) == table(SCRIPT)


def test_the_tags_are_the_one_the_app_bundles() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    bundled = set(TAG.findall(str(project)))
    template = (TEMPLATE / "pyproject.toml").read_text(encoding="utf-8")
    for text in (SCRIPT, APP, template):
        assert set(TAG.findall(text)) == bundled
