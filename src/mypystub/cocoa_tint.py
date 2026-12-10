"""macOS: the launcher's DetailedList (``toga.register_impl``).

Toga's Cocoa ``DetailedList`` draws each row's icon itself (``drawInRect`` in
its ``TogaDetailedCell``), as it is, so the launcher's black line-art icons
stay black in dark mode and on a selected row. And a right-click selects the
row before showing its actions, which runs it (see :mod:`cocoa_list`).

:func:`register` gives Toga a DetailedList whose cell draws an icon
:func:`mark`-ed here in the colour Toga uses for the row's text: the text
colour, or the selected-text colour on a selected row in the key window. Any
other icon, such as a prototype's own, keeps its colours. The cell then draws
exactly as Toga's does. Its table view is :mod:`cocoa_list`'s, whose context
menu doesn't select. Off macOS, or once Toga has loaded its own DetailedList,
it does nothing.
"""

import logging
import sys
from typing import Any

import toga

from . import cocoa_list, impls

log = logging.getLogger(__name__)

# Addresses of the NSImages to draw in the row's text colour
_marked: set[int] = set()
_registered = False


def pointer(native: Any) -> int:
    """A native object's address, or 0 if it has none."""
    ptr = getattr(native, "ptr", None)
    return int(getattr(ptr, "value", None) or 0)


def mark(native: Any) -> None:
    """Draw `native`, an NSImage, in the row's text colour in a list."""
    _marked.add(pointer(native))


def marked(native: Any) -> bool:
    """Whether `native` is drawn in the row's text colour (see :func:`mark`)."""
    return native is not None and pointer(native) in _marked


def register() -> bool:
    """Register the DetailedList, if it can be; False off macOS.

    Call it before any DetailedList is made: lists made earlier keep Toga's
    own.
    """
    global _registered
    if sys.platform != "darwin":
        return False
    if not _registered:  # a later launcher on the same app: already in place
        _registered = impls.register(
            "DetailedList",
            make_implementation,
            "List icons not tinted, and right-click selects the row",
        )
    return _registered


def make_implementation() -> type:
    """Define, and so register, Toga's Cocoa DetailedList: marked icons tinted,
    right-click not selecting."""
    from rubicon.objc import objc_method, send_super  # pyright: ignore
    from rubicon.objc.runtime import objc_id  # pyright: ignore
    from toga_cocoa.libs import (  # pyright: ignore[reportMissingImports]
        NSBezierPath,
        NSColor,
        NSCompositingOperationSourceAtop,
        NSGraphicsContext,
        NSPoint,
        NSRect,
    )
    from toga_cocoa.widgets import detailedlist  # pyright: ignore

    def row_text_color(cell: Any) -> Any:
        """The colour Toga's cell gives the row's text (see its drawing)."""
        view = cell.controlView
        if (
            view
            and view.window
            and view.window.firstResponder == view
            and view.window.isKeyWindow()
            and cell.isHighlighted()
        ):
            return NSColor.alternateSelectedControlTextColor
        return NSColor.textColor

    def tinted(image: Any, color: Any) -> Any:
        """A copy of `image`, filled with `color` where it is opaque."""
        copy = image.copy()
        copy.lockFocus()
        color.set()
        NSGraphicsContext.currentContext.compositingOperation = (
            NSCompositingOperationSourceAtop
        )
        NSBezierPath.fillRect(NSRect(NSPoint(0, 0), copy.size))
        copy.unlockFocus()
        return copy

    class TintingDetailedCell(detailedlist.TogaDetailedCell):  # type: ignore[misc, valid-type, name-defined]
        """Toga's cell, drawing a marked icon in the row's text colour."""

        # Annotated as Toga's own method is: rubicon reads them as ObjC types,
        # which is also why this module doesn't postpone annotations
        @objc_method
        def drawInteriorWithFrame_inView_(self, cellFrame: NSRect, view) -> None:  # type: ignore[valid-type]
            attrs = self.objectValue.attrs
            icon = attrs["icon"]
            if marked(icon):
                try:
                    attrs["icon"] = tinted(icon, row_text_color(self))
                except Exception as error:  # noqa: BLE001  (drawn untinted instead)
                    log.warning(f"Couldn't tint a list icon: {error}")
            try:
                send_super(
                    __class__,
                    self,
                    "drawInteriorWithFrame:inView:",
                    cellFrame,
                    view,
                    argtypes=[NSRect, objc_id],
                )
            finally:
                attrs["icon"] = icon

    list_class = cocoa_list.make_list_class(detailedlist)

    @toga.register_impl("DetailedList")
    class LauncherDetailedList(detailedlist.DetailedList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's DetailedList, with the launcher's table view and cell."""

        def create(self) -> None:
            """Toga's own ``create``, with the launcher's two classes in it."""
            native = list_class.alloc().init()
            self.native_detailedlist = native
            native.interface = self.interface
            native.impl = self
            native.columnAutoresizingStyle = (
                detailedlist.NSTableViewColumnAutoresizingStyle.Uniform
            )
            native.focusRingType = detailedlist.NSFocusRingType.None_
            native.allowsMultipleSelection = False

            # Disable all actions by default.
            self.primary_action_enabled = False
            self.secondary_action_enabled = False

            self.native = detailedlist.RefreshableScrollView.alloc().initWithDocument(
                native
            )
            self.native.interface = self.interface
            self.native.impl = self

            column = detailedlist.NSTableColumn.alloc().initWithIdentifier("data")
            native.addTableColumn(column)
            self.columns = [column]
            column.dataCell = TintingDetailedCell.alloc().init()

            native.headerView = None
            native.delegate = native
            native.dataSource = native

            self.add_constraints()

    return LauncherDetailedList
