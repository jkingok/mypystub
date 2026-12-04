"""Android's Back, through Toga's ``back_callback`` (Android only).

``toga_android`` is imported inside :func:`register`, so this module imports
anywhere.
"""

from __future__ import annotations

import logging
from typing import Any

import toga

log = logging.getLogger(__name__)


def register() -> None:
    """Make Toga's Android App send Back to :func:`togax_jkingok.back.go_back`.

    Registered before the app is made, so Toga makes this class. The callback
    stays disabled until :func:`enable` says Back has somewhere to go.
    """
    from toga_android.app import (  # pyright: ignore[reportMissingImports]
        App as AndroidApp,
    )

    @toga.register_impl("App")
    class BackApp(AndroidApp):  # type: ignore[misc, valid-type]
        """Toga's Android App, answering Back with the app's handler."""

        HANDLES_BACK = True  # enable() may enable back_callback

        def android_handleOnBackPressed(self) -> None:
            """Back was pressed while the app said it would take it."""
            from . import back

            answer(self, back.go_back)


def answer(impl: Any, go_back: Any) -> None:
    """Run `go_back` for Back; if it declines, Android's default runs.

    `impl` is Toga's Android App. Declining shouldn't happen, as the callback
    is only enabled when there is somewhere to go, but Back must never be
    dead: step aside, dispatch again, and leave enabling to the next update.
    """
    if not go_back():
        impl.back_callback.setEnabled(False)
        impl.native.getOnBackPressedDispatcher().onBackPressed()


def enable(app: Any, enabled: bool) -> None:
    """Enable or disable `app`'s Back callback, if its App is ours.

    An app run inside another (its App not made by :func:`register`) leaves
    that app's Back alone.
    """
    impl = getattr(app, "_impl", None)
    callback = getattr(impl, "back_callback", None)
    if callback is not None and getattr(impl, "HANDLES_BACK", False):
        callback.setEnabled(enabled)
