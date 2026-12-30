"""Copy and share what a finished run left in the Script tab.

Two buttons, with the Logs tab's symbols, at the end of the row that says how
the run ended. They show only once nothing is writing to the tab, and only if
there is something in it, so they are never in the way of a running script, its
questions, or typing into the Experimental Console.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import toga
from togax_jkingok import clipboard

from . import share_items
from .errors import guarded
from .ui_base import PrototypeBase
from .ui_helpers import (
    COPY_SYMBOL,
    SHARE_SYMBOL,
    SYMBOL_SIZE,
    narrow_buttons,
    open_share_sheet,
)

log = logging.getLogger(__name__)

# Both the same, whatever each symbol's own width; also Android's touch size
BUTTON_WIDTH = 48


class OutputMixin(PrototypeBase):
    """The Script tab's Copy and Share, and copying text for any tab."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        self.output_title = ""  # what wrote what's in the Script tab
        self.output_copy = toga.Button(
            COPY_SYMBOL,
            on_press=self.handle_output_copy,
            font_size=SYMBOL_SIZE,
            width=BUTTON_WIDTH,
        )
        self.output_share = toga.Button(
            SHARE_SYMBOL,
            on_press=self.handle_output_share,
            font_size=SYMBOL_SIZE,
            width=BUTTON_WIDTH,
        )
        self.output_actions = narrow_buttons(
            toga.Row(
                children=[self.output_copy, self.output_share],
                gap=4,
                margin_right=4,  # clear of the screen's edge
                display="none",
            )
        )
        self.script_activity.add(self.output_actions)

    def output_text(self) -> str:
        """What the Script tab shows: the console's text, or both panes'."""
        shown: Any = self.script_output.children[0]
        output, errors = str(shown.value), str(self.error_text.value)
        if output and errors:
            return f"{output.rstrip()}\n\nErrors and warnings:\n{errors}"
        return output or errors

    def choose_output(self) -> None:
        """Something is about to use the Script tab: its buttons go."""
        self.output_actions.style.display = "none"
        super().choose_output()

    def offer_output(self, title: str) -> None:
        """`title` has finished with the Script tab: offer what it left there."""
        self.output_title = title
        shown = bool(self.output_text().strip())
        self.output_actions.style.display = "pack" if shown else "none"

    async def copy_text(self, text: str, what: str, title: str) -> None:
        """Copy `text` (`what`, such as "log") and say so, or suggest Share."""
        if not text:
            await self.info(f"The {what} is empty.", title)
            return
        try:
            copied = clipboard.write_text(text)
        except Exception as error:  # noqa: BLE001  (Android: too big for it)
            log.warning(f"The {what} ({len(text)} characters) wasn't copied: {error}")
            copied = False
        if copied:
            await self.info(f"The {what} is on the clipboard.", title)
        else:
            await self.error(
                f"Couldn't copy the {what}. Use {SHARE_SYMBOL} to share it as a file.",
                title,
            )

    @guarded
    async def handle_output_copy(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Copy everything in the Script tab."""
        await self.copy_text(self.output_text(), "output", "Copy Output")

    @guarded
    async def handle_output_share(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Share everything in the Script tab, as a text file."""
        copy = share_items.output_file(
            self.output_text(), Path(self.cache_path), self.output_title
        )
        if not open_share_sheet(widget, copy):
            await self.info(
                "This device has nowhere to share the output.", "Share Output"
            )
