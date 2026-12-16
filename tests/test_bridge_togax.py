"""The launcher's own use of togax_jkingok: what the package can't test itself.

The package's tests live in its own repository. These check MyPyStub's code
that sits on top of it: the bridge's paste, the Share button's availability and
log copy, and that bridge.py doesn't look up an Objective-C class the package
already does.
"""

from __future__ import annotations

import asyncio
import re
import sys
import types
from pathlib import Path
from typing import Any

import pytest
import togax_jkingok
from togax_jkingok import share

import mypystub
from mypystub import bridge, share_items

PACKAGE = Path(togax_jkingok.__file__).parent
BRIDGE = Path(mypystub.__file__).parent / "bridge.py"
LOOKUP = re.compile(r"\bObjCClass\(\s*\"(\w+)\"\s*\)")


class Item:
    """A ClipData.Item."""

    def __init__(self, text: str | None) -> None:
        self.text = text

    def getText(self) -> str | None:
        return self.text


class Clip:
    """A ClipData."""

    def __init__(self, items: list[Item]) -> None:
        self.items = items

    def getItemCount(self) -> int:
        return len(self.items)

    def getItemAt(self, index: int) -> Item:
        return self.items[index]


class Manager:
    """A ClipboardManager."""

    def __init__(self, clip: Clip | None) -> None:
        self.clip = clip

    def setPrimaryClip(self, clip: Clip) -> None:
        self.clip = clip

    def hasPrimaryClip(self) -> bool:
        return self.clip is not None

    def getPrimaryClip(self) -> Clip | None:
        return self.clip


def run_private(coroutine: Any) -> Any:
    """Run `coroutine` on a loop of its own, leaving the current loop alone.

    asyncio.run() would leave none current, which later UI tests need.
    """
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coroutine)
    finally:
        loop.close()


def fake_java(monkeypatch: pytest.MonkeyPatch, manager: Manager | None) -> None:
    """Install a ``java`` module whose activity hands out `manager`."""

    class Activity:
        def getSystemService(self, name: str) -> Manager | None:
            return manager

    classes: dict[str, Any] = {
        "org.beeware.android.MainActivity": types.SimpleNamespace(
            singletonThis=Activity()
        ),
        "android.content.Context": types.SimpleNamespace(CLIPBOARD_SERVICE="clip"),
        "android.content.ClipData": types.SimpleNamespace(
            newPlainText=lambda label, text: Clip([Item(text)])
        ),
    }
    module = types.ModuleType("java")
    module.jclass = classes.__getitem__  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "java", module)


def test_bridge_pastes_text_on_android(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    fake_java(monkeypatch, Manager(Clip([Item("x = 1")])))
    monkeypatch.setattr(sys, "platform", "android")
    assert run_private(bridge.read_pasteboard(tmp_path)) == ("text", "x = 1")


@pytest.mark.parametrize(
    ("platform", "offered"),
    [
        ("ios", True),
        ("android", True),
        ("darwin", True),
        ("win32", True),
        ("linux", True),
        ("emscripten", False),
    ],
)
def test_the_share_button_follows_the_package(
    monkeypatch: pytest.MonkeyPatch, platform: str, offered: bool
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert share_items.share_available() is share.available() is offered


def test_the_log_is_shared_as_a_fresh_text_copy(tmp_path: Path) -> None:
    log = tmp_path / "app_runtime.log"
    log.write_text("line one\n")
    cache = tmp_path / "cache"
    name = "MyPyStub log {stamp}.txt"
    first = share_items.log_copy(log, cache, name)
    assert first.parent == cache / share_items.SHARE_FOLDER
    assert first.name.startswith("MyPyStub log ") and first.suffix == ".txt"
    assert first.read_text() == "line one\n"
    first.rename(first.with_name("MyPyStub log old.txt"))
    log.write_text("line two\n")
    second = share_items.log_copy(log, cache, name)
    assert [p.name for p in second.parent.iterdir()] == [second.name]
    assert second.read_text() == "line two\n"


def lookups(path: Path) -> set[str]:
    return set(LOOKUP.findall(path.read_text(encoding="utf-8")))


def test_bridge_doesnt_repeat_the_packages_classes() -> None:
    package = {name for p in PACKAGE.glob("*.py") for name in lookups(p)}
    assert package
    assert not package & lookups(BRIDGE)
