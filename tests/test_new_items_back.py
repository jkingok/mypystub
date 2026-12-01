"""A new project's Back on Android: Toga's back_callback, from its bootstrap.

The callback is enabled only while the window's ``content_stack`` has
something to go back to, so Android shows the right predictive back
animation. Skipped where toga_dummy isn't installed, such as on device.
"""

import importlib
import sys
import types
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import new_items


@pytest.fixture
def bootstrap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A new project's bootstrap module, importable as `weather_now`."""
    project = new_items.create_project(tmp_path, "Weather Now")
    monkeypatch.syspath_prepend(str(project / "src"))
    importlib.invalidate_caches()
    yield importlib.import_module("weather_now.bootstrap")
    for name in [n for n in sys.modules if n.startswith("weather_now")]:
        sys.modules.pop(name, None)


class Callback:
    def __init__(self) -> None:
        self.enabled = False

    def setEnabled(self, enabled: bool) -> None:
        self.enabled = enabled


def test_the_callback_follows_the_stack(app: toga.App, bootstrap: Any) -> None:
    host = bootstrap.Bootstrap.__new__(bootstrap.Bootstrap)
    window = types.SimpleNamespace(content_stack=[])
    callback = Callback()
    host.__dict__.update(window=window, _impl=types.SimpleNamespace())
    host.update_back()  # no callback (not Android): nothing to do
    host._impl.back_callback = callback
    host.update_back()
    assert callback.enabled is False
    window.content_stack.append(("Earlier", toga.Box()))
    host.update_back()
    assert callback.enabled is True
    del window.content_stack
    host.update_back()
    assert callback.enabled is False


def test_setting_the_windows_content_updates_back(
    app: toga.App, bootstrap: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The protocol pushes or pops, then sets the content: Back is updated then."""
    calls: list[str] = []
    monkeypatch.setattr(app, "update_back", lambda: calls.append("update"), False)
    window = bootstrap.BackWindow(title="Back")
    try:
        box = toga.Box()
        window.content = box
        assert window.content is box and calls
    finally:
        window.close()


def test_register_android_back_pops_or_falls_through(
    bootstrap: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    dispatched: list[str] = []

    class AndroidApp:
        def __init__(self) -> None:
            self.back_callback = Callback()
            self.back_callback.enabled = True
            self.native = types.SimpleNamespace(
                getOnBackPressedDispatcher=lambda: types.SimpleNamespace(
                    onBackPressed=lambda: dispatched.append("android")
                )
            )

    module = types.ModuleType("toga_android.app")
    module.App = AndroidApp  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_android", types.ModuleType("toga_android"))
    monkeypatch.setitem(sys.modules, "toga_android.app", module)
    registered: dict[str, Any] = {}
    monkeypatch.setattr(
        toga, "register_impl", lambda name: lambda cls: registered.setdefault(name, cls)
    )
    bootstrap.register_android_back()
    impl = registered["App"]()
    answers = [True, False]
    updates: list[bool] = []
    impl.interface = types.SimpleNamespace(
        go_back=lambda: answers.pop(0), update_back=lambda: updates.append(True)
    )
    impl.android_handleOnBackPressed()
    assert dispatched == [] and impl.back_callback.enabled
    impl.android_handleOnBackPressed()  # nothing to pop after all
    assert dispatched == ["android"] and not impl.back_callback.enabled
    assert updates == [True, True]
