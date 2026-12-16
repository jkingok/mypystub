"""Open Documents in Files, on a Mac: Finder shows the folder."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

from mypystub import files_app


def test_open_is_the_fallback_when_appkit_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def run(args: list[str], check: bool) -> subprocess.CompletedProcess[bytes]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(files_app.sys, "platform", "darwin")
    monkeypatch.setattr(files_app, "open_in_finder", lambda folder: False)
    monkeypatch.setattr(files_app.subprocess, "run", run)
    assert files_app.open_in_files(tmp_path) is True
    assert calls == [["open", str(tmp_path)]]


def test_finder_is_asked_through_appkit_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No child process when NSWorkspace can show it (the sandboxed build)."""
    monkeypatch.setattr(files_app.sys, "platform", "darwin")
    monkeypatch.setattr(files_app, "open_in_finder", lambda folder: True)
    monkeypatch.setattr(
        files_app.subprocess, "run", lambda *a, **k: pytest.fail("ran open")
    )
    assert files_app.open_in_files(tmp_path) is True


@pytest.mark.skipif(
    importlib.util.find_spec("toga_cocoa") is not None, reason="has toga-cocoa"
)
def test_without_appkit_finder_is_not_asked(tmp_path: Path) -> None:
    assert files_app.open_in_finder(tmp_path) is False
