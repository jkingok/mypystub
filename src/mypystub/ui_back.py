"""The system Back button: what it does on each screen (Android and iOS).

The platform part is :mod:`togax_jkingok.back`: on Android the Back gesture or
button, through Toga's own ``back_callback``; on iOS a Back button in the
navigation bar. Both reach :meth:`BackMixin.handle_back`, which decides what
Back means here: what the screen's own Back, Cancel or Done does, goes up a level in the list, or back to the tab shown
before. When there is nowhere further back, or a prototype is showing, it does
nothing of its own and Android does its usual thing.

=========================  =================================================
Showing                    Back
=========================  =================================================
A screen of ours           its own Back, Cancel or Done (``push_screen``)
A prototype's takeover     left to Android: the prototype doesn't know about
                           our Back, and its own may do more than pop (save,
                           confirm). A prototype that wants Back handles it
                           itself, with its own callback, which Android asks
                           before ours.
List: a package            the folder it is in
List: a folder             the folder above it
List: a category           the list of categories
Any tab, otherwise         the tab shown before it, in the order they were
                           shown
The first tab shown        left to Android: it leaves the app
=========================  =================================================

Android has to know *before* Back is pressed whether the app will take it, to
show the right predictive back animation (a peek at the previous screen, or at
the home screen). So the callback is enabled only while :meth:`can_go_back`
says there is somewhere to go, and :meth:`update_back` sets it again whenever
what is showing changes: a push or pop of the content stack, a tab shown, or
the list moving.

iOS has no system Back, so the navigation bar's Back button is shown only while
:meth:`can_go_back` is true. Where the table says "left to Android", iOS shows
no button.

Kept to the launcher's own state, so it is tested on desktop.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import toga

from togax_jkingok import back

from .ui_base import PrototypeBase

# Removes the launcher's handler from togax_jkingok.back: one launcher's at a time
_added: list[Callable[[], None]] = []


class BackMixin(PrototypeBase):
    """Routes the system Back button to the right action for what is showing."""

    TAB_HISTORY = 20  # tabs remembered for Back

    def note_tab(self, name: str) -> None:
        """Record that tab `name` is showing (a repeat isn't recorded twice)."""
        self.update_back()
        if self.tab_history and self.tab_history[-1] == name:
            return
        self.tab_history.append(name)
        del self.tab_history[: -self.TAB_HISTORY]

    def update_back(self) -> None:
        """Enable Back (Android's callback, iOS's button) if it has a place, soon.

        On the next turn of the loop, as a change is reported before it is
        finished (a push reaches the stack before the window shows it).
        """
        if self._back_pending:
            return
        self._back_pending = True
        self.app.loop.call_soon(self.apply_back)

    def apply_back(self) -> None:
        """Enable (Android) or show (iOS) Back for what is showing now.

        :mod:`togax_jkingok.back` does it for the platform, asking
        :meth:`can_go_back` and doing :meth:`handle_back`, unless a handler a
        prototype added over ours takes Back first.
        """
        self._back_pending = False
        if not self._back_added:  # once: a prototype's may stack on it
            for remove in _added:  # an earlier launcher's (Android remade it)
                remove()
            _added[:] = [back.add_handler(self.app, self.can_go_back, self.handle_back)]
            self._back_added = True
        back.update()

    def can_go_back(self) -> bool:
        """Whether :meth:`handle_back` would take Back now, without doing it."""
        mw = self.app.main_window
        if not isinstance(mw, toga.MainWindow):
            return False
        if self.tabs is not None and mw.content is self.tabs:
            current: Any = self.tabs.current_tab
            name = str(current.text) if current is not None else ""
            if name == "List" and self.can_list_up():
                return True
            history = self.tab_history
            shown = len(history) + (not history or history[-1] != name)
            return shown > 1
        stack = self.content_stack()
        return bool(self.screen_bases) and len(stack) == self.screen_bases[-1] + 1

    def can_list_up(self) -> bool:
        """Whether the list has a level above the one showing."""
        return (
            self.package_dir is not None
            or bool(self.subfolder.parts)
            or self.category is not None
        )

    def handle_back(self) -> bool:
        """Do what Back means here. False to leave it to Android."""
        mw = self.app.main_window
        assert isinstance(mw, toga.MainWindow)
        stack = self.content_stack()
        if self.tabs is not None and mw.content is self.tabs:
            return self.back_in_tabs()
        if self.screen_bases and len(stack) == self.screen_bases[-1] + 1:
            # One of our screens is on top: its own Back, Cancel or Done
            self.back_actions[-1]()
            return True
        # A prototype is showing: its Back is its own business
        return False

    def back_in_tabs(self) -> bool:
        """Back on the tabs: up the list first, then the tab shown before."""
        current: Any = self.tabs.current_tab
        name = str(current.text) if current is not None else ""
        self.note_tab(name)  # in case the switch hasn't been recorded yet
        if name == "List" and self.list_up():
            return True
        if len(self.tab_history) > 1:
            self.tab_history.pop()
            # Recorded again as it shows, but it is already the last entry
            self.tabs.current_tab = self.tab_history[-1]
            return True
        return False

    def list_up(self) -> bool:
        """Go up a level in the list. False at the list of categories."""
        if not self.can_list_up():
            return False
        if self.package_dir is not None:
            self.package_dir = None
        elif self.subfolder.parts:
            self.subfolder = self.subfolder.parent
        else:
            self.show_category(None)
        self.reload_menu(self.script_list)
        self.remember()
        return True
