"""The iOS main window, made for the app's scene so its safe area is right.

Toga makes its iOS window with ``initWithFrame:`` while the app starts, and
the scene delegate attaches it to the scene afterwards. Such a window keeps
its portrait safe-area insets after the device turns (#305), so whatever reads
them, :class:`~togax_jkingok.SafeArea` included, puts content under the notch.
A window made with ``initWithWindowScene:``, as Apple's templates make theirs,
turns with the device.

:func:`use_scene_window` registers a MainWindow implementation with Toga
(``toga.platform.register_impl``) that makes its UIWindow that way: the window
Toga made at start-up is replaced, with its content, by one made for the scene
as the scene delegate collects it. Nothing changes in Toga, or in how an app
uses ``toga.MainWindow``. iOS has only the one window, so its insets hold for
the whole app.

Importing :mod:`togax_jkingok` calls it, so an app that imports the package
before making its main window (at module level, as usual) gets it. Off iOS it
does nothing. SafeArea reads only the window's own insets, and warns once if
the window wasn't made for its scene: the swap relies on how toga_iOS makes
and attaches its window (``native``, read by its scene delegate), which isn't
public API.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

log = logging.getLogger(__name__)

# Addresses of the native windows made for their scene
_made: set[int] = set()


def use_scene_window(factory: Any = None) -> bool:
    """Have new iOS main windows made for the app's scene.

    Returns whether it was registered: not off iOS, and not once Toga has
    loaded its own MainWindow (one already exists) or something else has
    registered one. `factory` is Toga's implementation factory, for tests.
    """
    if sys.platform != "ios":
        return False
    try:
        from . import _ios_scene_window
    except ImportError:  # no toga_iOS (an import check pretending to be iOS)
        return False
    return _ios_scene_window.register(factory)


def made_for_scene(window: Any) -> bool:
    """Whether `window`, a native UIWindow, was made for its scene here."""
    return window is not None and pointer(window) in _made


def remember(window: Any) -> None:
    """Note that `window` was made for its scene (see :func:`made_for_scene`)."""
    _made.add(pointer(window))


def pointer(native: Any) -> int:
    """A native object's address, or 0 if it has none."""
    ptr = getattr(native, "ptr", None)
    return int(getattr(ptr, "value", None) or 0)
