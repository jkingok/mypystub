"""iOS: a tab is laid out again whenever UIKit gives it a new size.

Toga's iOS OptionContainer lays a tab out when it's selected, but doesn't hear
when UIKit sizes the tab's view afterwards. With iPadOS 26's floating tab bar a
tab that wasn't on screen at launch is still 0 by 0 then, so it shows blank
until something else (a rotation) lays it out.

:func:`register` gives Toga (``toga.register_impl``) an OptionContainer that
does what Toga's window does for its own content: it refreshes a tab on a
change of size. When a tab first has a size, ``on_select`` is sent again, so
that what was done on selecting it (such as scrolling the log to its end) is
done again now that it can be seen.

Toga makes the tab bar opaque, and UIKit keeps a tab's view clear of an opaque
bar. On iPad it also takes the bar's height off the bottom, although the bar
is at the top, which left a gap as tall as the bar under every tab. A tab whose content is a :class:`togax_jkingok.SafeArea` keeps
clear of the bars itself, from its safe area, so its view is let under them
(``extendedLayoutIncludesOpaqueBars``) and fills the window. Other content,
such as a script's, keeps Toga's layout. Off iOS it does nothing.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

import toga

from . import impls

_registered = False


def resized(container: Any, on_shown: Callable[[], Any] | None) -> None:
    """A tab container's ``on_native_layout``: refresh its content on a new size.

    `on_shown` is called when the tab first has a size.
    """
    size = (float(container.width), float(container.height))
    last: tuple[float, float] | None = getattr(container, "_tab_size", None)
    if container.content is None or last == size:
        return
    shown = size[0] > 0 and size[1] > 0 and not (last and min(last) > 0)
    container._tab_size = size
    container.content.interface.refresh()
    if shown and on_shown is not None:
        on_shown()


def keeps_clear_itself(widget: Any) -> bool:
    """Whether a tab's content (a widget impl) is a SafeArea, padded for the bars."""
    from togax_jkingok import SafeArea

    return isinstance(getattr(widget, "interface", None), SafeArea)


def make_implementation() -> type:
    """Define, and so register, Toga's iOS OptionContainer whose tabs follow their size."""
    from toga_iOS.widgets import optioncontainer  # pyright: ignore

    @toga.register_impl("OptionContainer")
    class SizedOptionContainer(optioncontainer.OptionContainer):  # type: ignore[misc, valid-type, name-defined]
        """Toga's OptionContainer, laying a tab out again on a new size."""

        def add_option(self, index: int, *args: Any, **kwargs: Any) -> None:
            super().add_option(index, *args, **kwargs)
            container = self.sub_containers[index]
            container.on_native_layout = self.tab_resized
            widget = args[1] if len(args) > 1 else kwargs.get("widget")
            if keeps_clear_itself(widget):
                container.controller.extendedLayoutIncludesOpaqueBars = True

        def tab_resized(self, container: Any) -> None:
            resized(container, self.interface.on_select)

    return SizedOptionContainer


def register() -> bool:
    """Register the OptionContainer, if it can be; False off iOS."""
    global _registered
    if sys.platform != "ios":
        return False
    if not _registered:  # a later launcher on the same app: already in place
        _registered = impls.register(
            "OptionContainer",
            make_implementation,
            "Tabs first shown at 0 by 0 stay blank",
        )
    return _registered
