"""Back, the way each platform has it: Android's system Back, an iOS bar button.

The app says where Back goes; this module wires it to the platform. Call
:func:`prepare` before the ``toga.App`` is made (Android has to make Toga's App
implementation ours), then :func:`add_handler` once the app exists, and
:func:`update` whenever what is showing changes::

    back.prepare()
    app = MyApp()
    ...
    back.add_handler(app, can_go_back=screens_open, go_back=close_screen)
    back.update()  # after each push or pop of a screen

Handlers stack: the latest added that can go back takes it, so a screen shown
over the app can take Back while it shows (see :func:`add_handler`).

- **Android:** Toga's ``back_callback`` takes the system Back gesture or button.
  Android has to know *before* Back is pressed whether the app takes it (for
  predictive back), so :func:`update` enables the callback only while
  `can_go_back` says there is somewhere to go. Otherwise Android does its usual
  thing (leaves the app). An app run inside another (Toga's App not made here)
  keeps that app's Back.
- **iOS:** there is no system Back, so a ``chevron.backward`` button is shown at
  the left of the main window's navigation bar while `can_go_back` is true, as
  the system's own Back is shown in a navigation controller.
- **Elsewhere:** nothing; the app's own buttons do.

`go_back` returns whether it went back; if it declines (or fails) on Android,
Android's default Back runs instead, so Back is never dead.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

PLATFORM = sys.platform  # whose Back this is (set by tests)
_app: Any = None
# (can_go_back, go_back) pairs, the latest added first in line
_handlers: list[tuple[Callable[[], bool], Callable[[], bool]]] = []


def prepare() -> bool:
    """Make Toga's Android App take Back. Before the app is made; Android only.

    Returns whether it registered (False elsewhere: nothing to prepare).
    """
    if PLATFORM != "android":
        return False
    from . import _android_back

    _android_back.register()
    return True


def system_back() -> bool:
    """Whether Back is the platform's here: Android's, or the iOS bar button.

    An app can leave out its own Back buttons where it is, as they'd be a
    second Back. Elsewhere (desktops) the app's own buttons are the only Back.
    """
    return PLATFORM in ("android", "ios")


def add_handler(
    app: Any, can_go_back: Callable[[], bool], go_back: Callable[[], bool]
) -> Callable[[], None]:
    """Have Back on `app` ask `can_go_back` and, if it says yes, do `go_back`.

    Handlers stack, as Android's own Back callbacks do: the one added last is
    asked first, and Back goes to the first that can go back. So a screen shown
    over an app (a prototype's takeover in a launcher) takes Back while it
    shows, and the app below gets it again once that says no. Returns a
    function that removes the handler; call :func:`update` after it.
    """
    global _app
    _app = app
    handler = (can_go_back, go_back)
    _handlers.append(handler)

    def remove() -> None:
        if handler in _handlers:
            _handlers.remove(handler)

    return remove


def _asks(can: Callable[[], bool]) -> bool:
    """What `can` says, or False if it fails."""
    try:
        return bool(can())
    except Exception as error:  # noqa: BLE001  (Back must keep working)
        log.warning(f"Couldn't tell where Back goes: {error}")
        return False


def _taker() -> Callable[[], bool] | None:
    """The go_back of the latest handler that can go back now, or None."""
    for can, go in reversed(_handlers):
        if _asks(can):
            return go
    return None


def can_go_back() -> bool:
    """Whether some handler's Back has somewhere to go now."""
    return _taker() is not None


def go_back() -> bool:
    """Do Back with the handler that takes it, then :func:`update`.

    False if none can, or it declined or failed.
    """
    go = _taker()
    try:
        went = bool(go()) if go is not None else False
    except Exception as error:  # noqa: BLE001  (never raised into the platform)
        log.warning(f"Back failed: {error}")
        went = False
    update()
    return went


def update() -> None:
    """Show (iOS) or enable (Android) Back if it has somewhere to go now.

    Call it once a change has shown: a screen pushed or popped, a tab chosen.
    """
    if _app is None:
        return
    try:
        if PLATFORM == "android":
            from . import _android_back

            _android_back.enable(_app, can_go_back())
        elif PLATFORM == "ios":
            from . import _ios_back

            _ios_back.show(_app.main_window, can_go_back(), go_back)
    except Exception as error:  # noqa: BLE001  (Back must keep working)
        log.warning(f"Couldn't update Back: {error}")
