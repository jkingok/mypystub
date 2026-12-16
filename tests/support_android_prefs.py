"""A stand-in for Android's SharedPreferences, shared by the Android tests."""

from __future__ import annotations

from typing import Any


class Prefs:
    """SharedPreferences that keep their values in a dict and count commits."""

    def __init__(self) -> None:
        self.values: dict[str, Any] = {}
        self.commits = 0
        self.names: list[tuple[str, int]] = []  # getSharedPreferences calls

    def getBoolean(self, key: str, default: bool) -> bool:
        return self.values.get(key, default)

    def edit(self) -> Prefs.Editor:
        return Prefs.Editor(self)

    class Editor:
        def __init__(self, prefs: Prefs) -> None:
            self.prefs, self.pending = prefs, {}

        def putBoolean(self, key: str, value: bool) -> Prefs.Editor:
            self.pending[key] = value
            return self

        def commit(self) -> bool:
            self.prefs.values.update(self.pending)
            self.prefs.commits += 1
            return True

    def opener(self, name: str, mode: int) -> Prefs:
        """What ``Context.getSharedPreferences`` returns: these preferences."""
        self.names.append((name, mode))
        return self
