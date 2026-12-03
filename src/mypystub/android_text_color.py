"""Android: a disabled button must keep the theme's disabled text colour.

Toga's ``TextViewWidget`` remembers a widget's default text colour as one
colour (``getCurrentTextColor``) and puts that back when the style's colour is
reset. That drops the theme's colour state list, so a disabled Material button
keeps its enabled white text on the pale disabled background.

:func:`install` makes Toga remember the whole state list (``getTextColors``)
instead, the fix in jkingok/beeware-toga#3. Remove this module once Toga has
it. Like :mod:`android_list` it reaches into ``toga_android``, so it does
nothing, and says so in the log, if that class no longer looks as expected.
Widgets made before it is installed keep Toga's behaviour.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

_installed = False


def cache_textview_defaults(self: Any) -> None:
    """Toga's method, remembering the whole text colour state list."""
    self._default_text_color = self.native.getTextColors()
    self._default_text_size = self.native.getTextSize()
    self._default_typeface = self.native.getTypeface()


def install() -> bool:
    """Use the replacement method; False if Toga isn't as expected here.

    Safe to call again: it only does anything the first time.
    """
    global _installed
    if _installed:
        return True
    try:
        from toga_android.widgets import label  # pyright: ignore

        widget = label.TextViewWidget
        widget.cache_textview_defaults  # noqa: B018 (it must exist to replace)
        widget.cache_textview_defaults = cache_textview_defaults
    except (ImportError, AttributeError) as error:
        log.warning(f"Disabled buttons keep their enabled text colour: {error}")
        return False
    _installed = True
    return True
