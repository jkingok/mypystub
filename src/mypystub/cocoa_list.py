"""macOS: right-clicking a list row must not also select it.

Toga's Cocoa ``DetailedList`` answers a right-click by selecting the row under
the pointer and then showing the swipe actions (here Info and Setup) as a menu.
Selecting calls ``on_select``, and ours runs the script or opens the folder, so
a right-click ran the row too. Worse, the menu items remember the row's number,
and once a folder has opened the list holds other rows: Setup or Info then
acted on whatever now has that number, so the categories' and ``..``'s own
Setup and Info couldn't be reached.

:func:`make_list_class` makes a subclass of Toga's table view whose context
menu is the same one, without the selection. That is how macOS lists usually
behave: the right-clicked row is outlined, not selected. It is also how Toga's
own Android (since beeware/toga#4967) and iOS lists show a row's actions: the
row isn't selected and ``on_select`` isn't called. The launcher's
DetailedList (registered by :mod:`cocoa_tint`) uses it. If ``toga_cocoa`` no
longer looks the way this expects, that DetailedList isn't registered and
Toga's own behaviour applies.
"""

from __future__ import annotations

from typing import Any


def menu_titles(impl: Any) -> list[tuple[str, str]]:
    """The enabled actions as (title, selector) pairs, in Toga's order."""
    items = []
    if impl.primary_action_enabled:
        items.append((impl.interface._primary_action, "primaryActionOnRow:"))
    if impl.secondary_action_enabled:
        items.append((impl.interface._secondary_action, "secondaryActionOnRow:"))
    return items


def make_list_class(module: Any) -> Any:
    """A subclass of Toga's ``TogaList`` whose context menu doesn't select.

    `module` is ``toga_cocoa.widgets.detailedlist``. AttributeError if Toga's
    list doesn't have what this menu needs.
    """
    from rubicon.objc import SEL, objc_method  # pyright: ignore[reportMissingImports]

    module.NSMenu  # noqa: B018 (the menu is made from it)
    for selector in ("primaryActionOnRow:", "secondaryActionOnRow:"):
        if not module.TogaList.instancesRespondToSelector(SEL(selector)):
            raise AttributeError(f"TogaList has no {selector}")

    class TogaListNoSelect(module.TogaList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's list, with a context menu that leaves the selection alone."""

        # No annotations: rubicon reads them as Objective-C types (an object in,
        # an object out, as Toga's own method has)
        @objc_method
        def menuForEvent_(self, event):
            items = menu_titles(self.impl)
            point = self.convertPoint(event.locationInWindow, fromView=None)
            row = self.rowAtPoint(point)
            popup = None
            if items and row >= 0:
                popup = module.NSMenu.alloc().initWithTitle("popup")
                for title, selector in items:
                    item = popup.addItemWithTitle(
                        title, action=SEL(selector), keyEquivalent=""
                    )
                    item.tag = row
            self.impl._popup = popup  # as Toga keeps it
            return popup

    return TogaListNoSelect
