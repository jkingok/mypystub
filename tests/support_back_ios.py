"""A stand-in for the iOS navigation bar, for the Back button's tests."""

import types
from typing import Any

import pytest

from togax_jkingok import _ios_back, back


class NavigationItem:
    """A UINavigationItem: only its left bar button item."""

    def __init__(self) -> None:
        self.leftBarButtonItem: Any = None
        self.sets = 0

    def setLeftBarButtonItem(self, item: Any, animated: bool) -> None:
        self.leftBarButtonItem = item
        self.sets += 1


def fake_window(item: NavigationItem) -> Any:
    """A Toga MainWindow on iOS, as far as its navigation item."""
    top = types.SimpleNamespace(navigationItem=item)
    controller = types.SimpleNamespace(topViewController=top)
    container = types.SimpleNamespace(controller=controller)
    return types.SimpleNamespace(_impl=types.SimpleNamespace(container=container))


def fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    """No button made yet and no handler: the modules keep both."""
    for name in ("_button", "_handler"):
        monkeypatch.setattr(_ios_back, name, None)
    monkeypatch.setattr(back, "_app", None)
    monkeypatch.setattr(back, "_handlers", [])


def as_ios(monkeypatch: pytest.MonkeyPatch, window: Any) -> None:
    """Back as on iOS, on `window`, with buttons made as plain objects."""
    real = _ios_back.show

    def show(_window: Any, shown: bool, on_back: Any) -> bool:
        return real(window, shown, on_back, make_item=object)

    monkeypatch.setattr(back, "PLATFORM", "ios")
    monkeypatch.setattr(_ios_back, "show", show)
