"""Share to MyPyStub on Android: offered in the share sheet, and received (#394)."""

from __future__ import annotations

import sys
import tomllib
import types
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga
from togax_jkingok import back, clipboard, incoming

from mypystub import app as app_module

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"


@pytest.fixture(autouse=True)
def no_handler() -> Iterator[None]:
    incoming._pending.clear()
    yield
    incoming.on_receive(None)
    incoming._pending.clear()


@pytest.fixture
def activity() -> ET.Element:
    """MainActivity, with what pyproject.toml has Briefcase add to it."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["briefcase"]
    android = config["app"]["mypystub"]["android"]
    return ET.fromstring(
        '<activity xmlns:android="http://schemas.android.com/apk/res/android" '
        f"{android['android_manifest_activity_attrs_extra_content']}>"
        f"{android['android_manifest_activity_extra_content']}</activity>"
    )


def offered(activity: ET.Element, action: str) -> list[tuple[str | None, str]]:
    """The (scheme, MIME type) pairs MainActivity declares for `action`."""
    return [
        (data.get(f"{ANDROID}scheme"), data.get(f"{ANDROID}mimeType", ""))
        for entry in activity.iter("intent-filter")
        if f"android.intent.action.{action}"
        in [a.get(f"{ANDROID}name") for a in entry.iter("action")]
        for data in entry.iter("data")
    ]


def test_the_share_sheet_offers_it_anything(activity: ET.Element) -> None:
    assert offered(activity, "SEND") == [(None, "*/*")]
    assert offered(activity, "SEND_MULTIPLE") == [(None, "*/*")]


def test_open_with_offers_it_documents_only(activity: ET.Element) -> None:
    """*/* would offer it contacts and photos; web links have no content scheme."""
    assert offered(activity, "VIEW") == [
        ("content", "text/*"),
        ("content", "application/*"),
    ]


def test_a_share_reaches_the_app_already_open(activity: ET.Element) -> None:
    assert activity.get(f"{ANDROID}launchMode") == "singleTask"


def test_the_launcher_prepares_to_receive(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both before the app is made, when Toga picks its App."""
    calls: list[str] = []
    monkeypatch.setattr(back, "prepare", lambda: calls.append("back"))
    monkeypatch.setattr(incoming, "prepare", lambda: calls.append("incoming"))
    monkeypatch.setattr(app_module, "MyApp", lambda: calls.append("app"))
    monkeypatch.setattr(app_module, "export_ssl_cert_bundle", lambda: None)
    app_module.bootstrap_application()
    assert calls == ["back", "incoming", "app"]


def test_a_share_that_recreates_the_activity_waits_for_the_new_ui(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Not given to the old one, whose Activity is gone."""
    java = types.ModuleType("java")
    java.jclass = lambda name: types.SimpleNamespace(singletonThis=object())  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "java", java)
    monkeypatch.setattr(app_module.sys, "platform", "android")
    old_ui: list[Any] = []
    incoming.on_receive(old_ui.append)
    text = clipboard.Text("print(1)\n", "tool.py")
    existing: Any = types.SimpleNamespace(
        _impl=types.SimpleNamespace(
            _listener=types.SimpleNamespace(native=object()),
            create=lambda: incoming.receive(text),
        ),
        windows=set(),
        commands=types.SimpleNamespace(on_change=None),
        prepare_folders=lambda: None,
    )
    monkeypatch.setattr(toga.App, "app", existing, raising=False)
    app_module.main()
    assert old_ui == []
    assert incoming.has_pending()
