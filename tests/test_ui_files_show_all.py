"""Setup's "Show all folders in Files" switch, on Android only."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import android_files_root, ui

LABEL = "Show all folders in Files (restart required)"


def switches(proto: ui.Prototype) -> list[toga.Switch]:
    found: list[toga.Switch] = []

    def walk(widget: toga.Widget) -> None:
        if isinstance(widget, toga.Switch):
            found.append(widget)
        for child in widget.children:
            walk(child)

    for widget in proto.setup_sections():
        walk(widget)
    return [s for s in found if s.text == LABEL]


def test_not_offered_on_ios_or_desktop(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert switches(proto) == []  # these tests run on desktop
    monkeypatch.setattr(android_files_root, "available", lambda: False)
    assert switches(proto) == []


def test_offered_on_android_with_the_saved_value(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[bool] = []
    monkeypatch.setattr(android_files_root, "available", lambda: True)
    monkeypatch.setattr(android_files_root, "current", lambda: True)
    monkeypatch.setattr(android_files_root, "change", saved.append)
    (switch,) = switches(proto)
    assert switch.value is True
    proto.handle_files_show_all_toggle(SimpleNamespace(value=False))  # type: ignore[arg-type]
    proto.handle_files_show_all_toggle(SimpleNamespace(value=True))  # type: ignore[arg-type]
    assert saved == [False, True]
