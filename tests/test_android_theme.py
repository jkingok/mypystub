"""Setup's Android theme choice, with Chaquopy and ThemeChoice.java faked.

Toga 0.6.0's Material 3 theme follows dark mode; users asked for it always
light (and so, always dark). The Java side (read at process start) is
checked here as text, against the names the Python side and the build use.
"""

from __future__ import annotations

import sys
import tomllib
import types
from pathlib import Path
from typing import Any

import pytest
import toga
from togax_jkingok import LabelledSelection

from mypystub import android_theme, ui

ROOT = Path(__file__).resolve().parent.parent
JAVA = ROOT / "assets" / "android" / "java" / "au" / "id" / "jking" / "mypystub"


class ThemeChoice:
    """The Java class: the saved choice, and what was asked of it."""

    def __init__(self, choice: str = "system") -> None:
        self.choice = choice
        self.calls: list[tuple[Any, str]] = []

    def get(self, activity: Any) -> str:
        return self.choice

    def set(self, activity: Any, choice: str) -> None:
        self.calls.append((activity, choice))
        self.choice = choice


# MainActivity, as far as Setup's other Android rows (Files' switch) read it
ACTIVITY = types.SimpleNamespace(
    getSharedPreferences=lambda name, mode: types.SimpleNamespace(
        getBoolean=lambda key, default: default
    )
)


def fake_java(
    monkeypatch: pytest.MonkeyPatch, theme: ThemeChoice | None
) -> ThemeChoice | None:
    """Android, with ThemeChoice built in (or, for None, an older build)."""

    def jclass(name: str) -> Any:
        if name == "org.beeware.android.MainActivity":
            return types.SimpleNamespace(singletonThis=ACTIVITY)
        if name == android_theme.JAVA_CLASS and theme is not None:
            return theme
        raise LookupError(f"java.lang.ClassNotFoundException: {name}")

    module = types.ModuleType("java")
    module.jclass = jclass  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "java", module)
    monkeypatch.setattr(sys, "platform", "android")
    return theme


def test_not_offered_off_android() -> None:
    assert not android_theme.available()
    assert android_theme.current() == android_theme.SYSTEM
    assert not android_theme.choose(android_theme.LIGHT)


def test_not_offered_by_an_older_build(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_java(monkeypatch, None)
    assert not android_theme.available()
    assert not android_theme.choose(android_theme.DARK)


def test_the_saved_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_java(monkeypatch, ThemeChoice("dark"))
    assert android_theme.available()
    assert android_theme.current() == android_theme.DARK


def test_an_unknown_saved_choice_is_the_system(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_java(monkeypatch, ThemeChoice("purple"))
    assert android_theme.current() == android_theme.SYSTEM


def test_choosing_saves_and_shows_it(monkeypatch: pytest.MonkeyPatch) -> None:
    theme = fake_java(monkeypatch, ThemeChoice())
    assert theme is not None
    assert android_theme.choose(android_theme.LIGHT)
    assert theme.calls == [(ACTIVITY, "light")]


def test_the_same_choice_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Not even the Activity: it would be made again for nothing."""
    theme = fake_java(monkeypatch, ThemeChoice("light"))
    assert theme is not None
    assert not android_theme.choose(android_theme.LIGHT)
    assert theme.calls == []


def test_an_unknown_choice_is_refused() -> None:
    with pytest.raises(ValueError, match="purple"):
        android_theme.choose("purple")


def selections(widgets: list[toga.Widget]) -> list[toga.Selection]:
    """Every Selection in `widgets` and their children."""
    found: list[toga.Selection] = []

    def walk(widget: toga.Widget) -> None:
        if isinstance(widget, toga.Selection):
            found.append(widget)
        for child in widget.children:
            walk(child)

    for widget in widgets:
        walk(widget)
    return found


def theme_choices(proto: ui.Prototype) -> list[toga.Selection]:
    """The theme's Selections in Setup, which has others (Backup versions)."""
    labels = list(android_theme.LABELS.values())
    return [
        choice
        for choice in selections(proto.setup_sections())
        if [row.value for row in choice.items] == labels
    ]


def test_setup_has_no_theme_off_android(proto: ui.Prototype) -> None:
    assert proto.theme_rows() == []
    assert theme_choices(proto) == []


def test_setup_shows_and_changes_the_theme(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch
) -> None:
    theme = fake_java(monkeypatch, ThemeChoice("light"))
    assert theme is not None
    [row] = proto.theme_rows()
    assert isinstance(row, LabelledSelection)  # "Theme: [choice]", as elsewhere
    [choice] = theme_choices(proto)
    assert [row.value for row in choice.items] == list(android_theme.LABELS.values())
    assert choice.value == android_theme.LABELS["light"]
    assert theme.calls == []  # showing it changes nothing
    choice.value = android_theme.LABELS["dark"]
    assert theme.calls == [(ACTIVITY, "dark")]


def test_the_java_side_agrees() -> None:
    """The choices, and the provider that applies the saved one at start."""
    java = (JAVA / "ThemeChoice.java").read_text()
    for key in android_theme.LABELS:
        assert f'= "{key}";' in java
    assert "ThemeChoice.install(" in (JAVA / "ThemeChoiceInitializer.java").read_text()


def test_the_build_includes_it() -> None:
    android = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["briefcase"][
        "app"
    ]["mypystub"]["android"]
    assert (
        "au.id.jking.mypystub.ThemeChoiceInitializer"
        in (android["android_manifest_application_extra_content"])
    )
    assert "androidx.appcompat:appcompat" in " ".join(
        android["build_gradle_dependencies"]
    )
