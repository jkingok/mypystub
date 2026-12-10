"""Android: a long press on a list row must not also select it.

Toga's Android ``DetailedList`` answers a long press by calling ``on_select``
and then showing the swipe actions (here Info and Setup) in a dialog. Our
``on_select`` runs the script, so a long press ran it too, while the dialog
that was meant to be the whole answer opened on top.

:func:`register` gives Toga (``toga.register_impl``) a DetailedList whose rows
answer a long press with the same dialog, without selecting the row. The
actions don't need the selection: they are given the row. If
``toga_android`` no longer looks the way this expects, it says so in the log
and Toga's own behaviour applies. Off Android it does nothing.
"""

from __future__ import annotations

import sys
import weakref
from typing import Any

import toga

from . import impls

_registered = False


def show_actions(module: Any, impl: Any, row_number: int) -> None:
    """Toga's long-press dialog for row `row_number`, without selecting it.

    `module` is ``toga_android.widgets.detailedlist``; the names used here are
    its own, so the dialog is exactly the one Toga builds.
    """
    interface = impl.interface
    with module.suppress_reference_error():
        actions = [
            action
            for action in [
                module.Action(
                    interface._primary_action,
                    interface.on_primary_action,
                    impl._primary_action_enabled,
                ),
                module.Action(
                    interface._secondary_action,
                    interface.on_secondary_action,
                    impl._secondary_action_enabled,
                ),
            ]
            if action.enabled
        ]
        if actions:
            row = interface.data[row_number]
            module.MaterialAlertDialogBuilder(impl._native_activity).setItems(
                [action.name for action in actions],
                module.DetailedListActionListener(actions, row),
            ).show()


def make_implementation() -> type:
    """Define, and so register, Toga's Android DetailedList whose long press doesn't select."""
    from android.view import View  # pyright: ignore[reportMissingImports]
    from java import dynamic_proxy  # pyright: ignore[reportMissingImports]
    from toga_android.widgets import detailedlist  # pyright: ignore

    for name in ("DetailedListActionListener", "Action", "suppress_reference_error"):
        getattr(detailedlist, name)
    if detailedlist.MaterialAlertDialogBuilder is None:
        raise AttributeError("no MaterialAlertDialogBuilder")

    class LongClickListener(dynamic_proxy(View.OnLongClickListener)):  # type: ignore[misc]
        """A row's long press: the actions, and nothing selected."""

        def __init__(self, impl: Any, row_number: int) -> None:
            super().__init__()
            self.impl = weakref.proxy(impl)
            self.row_number = row_number

        def onLongClick(self, _view: Any) -> bool:
            show_actions(detailedlist, self.impl, self.row_number)
            return True

    @toga.register_impl("DetailedList")
    class NoSelectDetailedList(detailedlist.DetailedList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's DetailedList, with :class:`LongClickListener` on each row."""

        def _make_row(self, container: Any, i: int, row: Any) -> None:
            super()._make_row(container, i, row)
            self._get_row(i).setOnLongClickListener(LongClickListener(self, i))

    return NoSelectDetailedList


def register() -> bool:
    """Register the DetailedList, if it can be; False off Android."""
    global _registered
    if sys.platform != "android":
        return False
    if not _registered:  # a later launcher on the same app: already in place
        _registered = impls.register(
            "DetailedList", make_implementation, "Long press still selects the row"
        )
    return _registered
