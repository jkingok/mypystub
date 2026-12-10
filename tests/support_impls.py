"""A stand-in for Toga's implementation factory, for ``toga.register_impl``.

The ``factory`` fixture replaces ``toga.platform.get_factory``, which
``register_impl`` (and the launcher's check before it) look up when called,
so a test sees what was registered without touching the real factory.
"""

from __future__ import annotations

from typing import Any

import pytest
import toga.platform


class Factory:
    """Toga's implementation factory: what is loaded, and what is registered."""

    def __init__(self, **loaded: Any) -> None:
        self.registered: dict[str, type] = {}
        for name, impl in loaded.items():
            setattr(self, name, impl)

    def register(self, name: str, impl: type) -> None:
        self.registered[name] = impl


@pytest.fixture(name="factory")
def factory_fixture(monkeypatch: pytest.MonkeyPatch) -> Factory:
    """A fresh Factory, standing in for Toga's own for the test."""
    made = Factory()
    monkeypatch.setattr(toga.platform, "get_factory", lambda interface=None: made)
    return made
