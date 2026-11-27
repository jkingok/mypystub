"""Start-up: an empty window first, then the launcher in it, or what went wrong."""

from __future__ import annotations

import inspect
import textwrap
from types import SimpleNamespace
from typing import Any

import toga

from mypystub import app as app_module


def test_startup_only_shows_an_empty_window() -> None:
    """Nothing that can fail runs where Toga calls it: the rest is scheduled."""
    source = textwrap.dedent(inspect.getsource(app_module.MyApp.startup))
    assert "toga.Box()" in source
    assert "call_soon(self.finish_startup)" in source
    assert "prepare_folders" not in source and "startup_into" not in source


def test_a_failed_start_shows_the_traceback(app: toga.App) -> None:
    """Nothing catches an error at start-up, so the window says what it was."""

    def broken() -> None:
        raise OSError("no data folder")

    window = SimpleNamespace(content=None)
    host: Any = SimpleNamespace(prepare_folders=broken, main_window=window)
    app_module.MyApp.finish_startup(host)
    label, report = window.content.children
    assert "couldn't start" in label.text
    assert "OSError: no data folder" in report.value
    assert report.readonly
