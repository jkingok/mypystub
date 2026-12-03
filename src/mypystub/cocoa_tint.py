"""macOS: list icons drawn in the row's text colour, as on iOS and Android.

Toga's Cocoa ``DetailedList`` draws each row's icon itself (``drawInRect`` in
its ``TogaDetailedCell``), as it is, so the launcher's black line-art icons
stay black in dark mode and on a selected row.

:func:`register` gives Toga (``toga.platform.register_impl``) a DetailedList
whose cell draws an icon :func:`mark`-ed here in the colour Toga uses for the
row's text: the text colour, or the selected-text colour on a selected row in
the key window. Any other icon, such as a prototype's own, keeps its colours.
The cell then draws exactly as Toga's does. Off macOS, or once Toga has loaded
its own DetailedList, it does nothing.
"""

import logging
import sys
from typing import Any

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


def register(factory: Any = None) -> bool:
    """Register the DetailedList, if it can be; False off macOS.

    Not once Toga has loaded a DetailedList, which would only affect lists made
    after it, with a warning, or something else has registered one. `factory`
    is Toga's implementation factory, for tests.
    """
    global _registered
    if sys.platform != "darwin":
        return False
    if _registered and factory is None:
        return True  # a later launcher on the same app: already in place
    from toga.platform import get_factory

    factory = get_factory() if factory is None else factory
    if "DetailedList" in vars(factory) or not hasattr(factory, "register"):
        log.warning("List icons not tinted: Toga's DetailedList is already in use")
        return False
    try:
        implementation = make_implementation()
    except (ImportError, AttributeError) as error:
        log.warning(f"List icons not tinted: {error}")
        return False
    factory.register("DetailedList", implementation)
    _registered = True
    return True


def make_implementation() -> type:
    """Toga's Cocoa DetailedList, with a cell that tints marked icons."""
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

    class TintingDetailedList(detailedlist.DetailedList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's DetailedList, with :class:`TintingDetailedCell`."""

        def create(self) -> None:
            super().create()
            self.columns[0].dataCell = TintingDetailedCell.alloc().init()

    return TintingDetailedList
