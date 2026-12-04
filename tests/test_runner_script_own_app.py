"""A script that makes its own Toga app gives the launcher's app back.

A Briefcase app's single file ends ``main().main_loop()``. Run as a script,
making the app replaced ``toga.App.app`` (and the backend's record of its app),
main_loop failed off the main thread, and every Toga dialog afterwards looked
for a main window on the script's app, which never made one.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from mypystub.runner import RunContext, UnsupportedGui, target_for


class BackendApp:
    """Stands in for toga_iOS's App, which records its one app on the class."""

    app: object = None

    def __init__(self, interface: object) -> None:
        BackendApp.app = self
        self.interface = interface


class FakeApp:
    """Stands in for toga.App: making one replaces the running app."""

    app: object = None

    def __init__(self) -> None:
        FakeApp.app = self
        self._impl = BackendApp(self)

    def main_loop(self) -> None:
        raise ValueError("signal only works in main thread of the main interpreter")


@pytest.fixture
def launcher(monkeypatch: pytest.MonkeyPatch) -> object:
    """A stand-in "toga" whose running app is the launcher's."""
    monkeypatch.setitem(sys.modules, "toga", SimpleNamespace(App=FakeApp))
    monkeypatch.setattr(FakeApp, "app", None)
    monkeypatch.setattr(BackendApp, "app", None)
    app = FakeApp()
    return app


def run_script(tmp_path: Path, text: str) -> None:
    script = tmp_path / "focus.py"
    script.write_text(text, encoding="utf-8")
    with RunContext(target_for(script, tmp_path)) as run:
        run.run()


@pytest.mark.parametrize(
    "text",
    [
        "import toga\ntoga.App().main_loop()\n",  # fails, as on iOS
        "import toga\napp = toga.App()\n",  # made, never run
    ],
)
def test_the_launchers_app_is_put_back(
    tmp_path: Path, launcher: FakeApp, text: str
) -> None:
    with pytest.raises(UnsupportedGui, match=r"focus\.py starts its own Toga app"):
        run_script(tmp_path, text)
    assert FakeApp.app is launcher
    assert BackendApp.app is launcher._impl  # pyright: ignore[reportAttributeAccessIssue]


def test_a_script_that_only_uses_the_app_is_left_alone(
    tmp_path: Path, launcher: FakeApp
) -> None:
    run_script(tmp_path, "import toga\nassert toga.App.app is not None\n")
    assert FakeApp.app is launcher


def test_its_own_errors_still_reach_the_launcher(
    tmp_path: Path, launcher: FakeApp
) -> None:
    with pytest.raises(ZeroDivisionError):
        run_script(tmp_path, "1 / 0\n")
