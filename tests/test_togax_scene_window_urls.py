"""The iOS main window hands URLs sent to the app to togax_jkingok.incoming.

Uses the UIKit stand-ins of tests/test_togax_scene_window.py.
"""

from __future__ import annotations

import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.test_togax_scene_window import (  # noqa: F401 (fixtures)
    FakeScene,
    HookedMainWindow,
    hooked,
    ios,
)
from togax_jkingok import clipboard, incoming


class FakeURL:
    """NSURL, recording its security-scoped access."""

    def __init__(self, url: str) -> None:
        self.absoluteString = url
        self.isFileURL = url.startswith("file:")
        self.accessing = False
        self.accessed = False

    def startAccessingSecurityScopedResource(self) -> bool:
        self.accessing = self.accessed = True
        return True

    def stopAccessingSecurityScopedResource(self) -> None:
        self.accessing = False


class FakeSet:
    """NSSet of UIOpenURLContext."""

    def __init__(self, *urls: FakeURL) -> None:
        self.contexts = [types.SimpleNamespace(URL=url) for url in urls]

    def allObjects(self) -> list[Any]:
        return self.contexts


@pytest.fixture
def received(
    hooked: Any,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[list[incoming.Received]]:
    """What reaches incoming's handler; copies go to tmp_path/received."""
    monkeypatch.setattr(hooked, "received_folder", lambda: tmp_path / "received")
    # toga_iOS's own hook does nothing by default
    monkeypatch.setattr(
        HookedMainWindow,
        "uikit_scene_openURLContexts",
        lambda self, scene, contexts: None,
        raising=False,
    )
    got: list[incoming.Received] = []
    incoming._pending.clear()
    incoming.on_receive(got.append)
    yield got
    incoming.on_receive(None)


def test_a_file_sent_to_the_running_app_is_copied_while_it_is_open(
    hooked: Any,  # noqa: F811
    received: list[incoming.Received],
    tmp_path: Path,
) -> None:
    source = tmp_path / "shared.py"
    source.write_text("print(1)\n")
    url = FakeURL(source.as_uri())
    impl = hooked.NotedMainWindow()
    impl.uikit_scene_openURLContexts(FakeScene(), FakeSet(url))
    assert len(received) == 1
    item = received[0]
    assert isinstance(item, clipboard.File)
    assert item.path.read_text() == "print(1)\n"
    assert url.accessed and not url.accessing


def test_urls_that_launch_the_app_come_with_the_scene(
    hooked: Any,  # noqa: F811
    received: list[incoming.Received],
    tmp_path: Path,
) -> None:
    """Only file URLs: any other URL is ignored."""
    source = tmp_path / "shared.py"
    source.write_text("x = 1\n")
    impl = hooked.NotedMainWindow()
    scene = FakeScene()
    urls = FakeSet(FakeURL("mypystub://x?text=hi"), FakeURL(source.as_uri()))
    options = types.SimpleNamespace(URLContexts=urls)
    impl.uikit_scene_willConnectToSession_options(scene.delegate, scene, None, options)
    assert len(received) == 1
    assert isinstance(received[0], clipboard.File)
    assert received[0].path.read_text() == "x = 1\n"


def test_an_unreadable_file_is_skipped(
    hooked: Any,  # noqa: F811
    received: list[incoming.Received],
    tmp_path: Path,
) -> None:
    url = FakeURL((tmp_path / "gone.py").as_uri())
    hooked.receive_url_contexts(FakeSet(url))
    assert received == []
    assert not url.accessing
