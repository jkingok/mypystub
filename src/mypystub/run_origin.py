"""The From the internet section of a row's Setup: where it came from, and updates.

Shown for something added with New › From Internet (see :mod:`origins`): its
address and version, a switch for looking for a newer version at launch, and
buttons to look now or to stop following it.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import PurePosixPath
from typing import Any

import toga
from togax_jkingok import Collapsible

from . import origins
from .errors import guarded

Ask = Callable[[str, str], Awaitable[bool]]
Tell = Callable[[str, str], Awaitable[None]]


class OriginSection:
    """Where one thing in Documents came from."""

    def __init__(
        self,
        key: PurePosixPath,
        store: Callable[[], origins.Store],
        *,
        ask: Ask,
        tell: Tell,
        on_check: Callable[[], Awaitable[None]],
    ) -> None:
        """`key` is its path in Documents; `on_check` looks for a newer version."""
        self.key = key
        self.store = store
        self.ask = ask
        self.tell = tell
        self.on_check = on_check
        origin = store().origins[key.as_posix()]
        self.version = toga.Label("", margin=(0, 8))
        self.switch = toga.Switch(
            "Check for updates when run",
            value=origin.check and not origin.target.pinned,
            enabled=not origin.target.pinned,
            on_change=self.toggle_check,
            margin=(4, 8),
        )
        self.check_button = toga.Button(
            "Check now",
            on_press=self.handle_check,
            enabled=not origin.target.pinned,
            flex=1,
            margin=4,
        )
        self.stop_button = toga.Button(
            "Stop following", on_press=self.stop, flex=1, margin=4
        )
        self.section = Collapsible(
            "From the internet",
            [
                toga.Label(origins.display_url(origin.url), margin=(0, 8)),
                self.version,
                self.switch,
                toga.Row(children=[self.check_button, self.stop_button]),
            ],
            open=True,
        )
        self.refresh()

    def refresh(self) -> None:
        """Show the version that's here now."""
        origin = self.store().origins.get(self.key.as_posix())
        if origin is None:
            return
        pinned = " (always this one)" if origin.target.pinned else ""
        self.version.text = f"Version {origin.short_version}{pinned}"

    async def report_error(self, error: Exception, where: str) -> None:
        """Where :func:`guarded` reports an error from one of the handlers."""
        await self.tell("Error", f"{type(error).__name__}: {error}\n\n(in {where})")

    @guarded
    def toggle_check(self, widget: toga.Switch, **kwargs: Any) -> None:
        self.store().change(self.key, check=bool(widget.value))

    @guarded
    async def handle_check(self, widget: toga.Widget | None = None, **kw: Any) -> None:
        self.check_button.enabled = False
        try:
            await self.on_check()
        finally:
            self.check_button.enabled = True
        self.refresh()

    @guarded
    async def stop(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Forget where it came from, after asking; the thing itself stays."""
        if not await self.ask(
            "Stop following",
            f"Stop looking for updates to {self.key.name}? The copy here stays.",
        ):
            return
        self.store().forget(self.key)
        self.section.style.display = "none"
