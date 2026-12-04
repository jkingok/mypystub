"""The iOS navigation bar's Back button (iOS; see :mod:`togax_jkingok.back`).

Toga's ``MainWindow`` on iOS sits in a ``UINavigationController`` (toga_iOS's
``NavigationContainer``), so the button is the ``leftBarButtonItem`` of its top
view controller's ``navigationItem``. Toga doesn't use that slot: it has no
toolbar on iOS. The button is a ``chevron.backward`` symbol, as the system's
own Back is (on iOS 26 that is all a Back shows, in a glass circle), labelled
"Back" for VoiceOver. The native calls follow the navbar.py prototype that
proved them on device.

Rubicon and toga_iOS are imported only when the button is made, so this
module imports anywhere, and :func:`show` is tested with a stand-in bar.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

SYMBOL = "chevron.backward"  # the SF Symbol of the system's Back
LABEL = "Back"  # what VoiceOver reads
UIBarButtonItemStylePlain = 0

# The Objective-C target of the button, and the Python handler it calls. The
# button holds its target weakly, so it is kept here.
_target: Any = None
_handler: Callable[[], Any] | None = None
_button: Any = None  # the bar button item, made once


def navigation_item(window: Any) -> Any:
    """The ``UINavigationItem`` whose bar `window` shows, or None.

    None where the window has no navigation controller: off iOS, or a Toga
    whose MainWindow is built differently.
    """
    impl = getattr(window, "_impl", None)
    container = getattr(impl, "container", None)
    controller = getattr(container, "controller", None) or getattr(
        getattr(impl, "native", None), "rootViewController", None
    )
    top = getattr(controller, "topViewController", None)
    return getattr(top, "navigationItem", None)


def show(
    window: Any,
    shown: bool,
    on_back: Callable[[], Any],
    make_item: Callable[[], Any] | None = None,
) -> bool:
    """Show or hide the Back button on `window`'s navigation bar.

    `on_back` runs when it is tapped. `make_item` makes the bar button item
    (the native one on iOS). Returns whether the bar could be reached.
    """
    global _handler, _button
    item = navigation_item(window)
    if item is None:
        return False
    _handler = on_back
    ours = _button is not None and item.leftBarButtonItem is _button
    if shown and not ours:
        if _button is None:
            _button = (make_item or make_native_item)()
        item.setLeftBarButtonItem(_button, animated=True)
    elif not shown and ours:
        # Only ours: a button a prototype put there is the prototype's
        item.setLeftBarButtonItem(None, animated=True)
    return True


def tapped() -> None:
    """The Back button was tapped: run the handler, never letting it raise."""
    if _handler is None:
        return
    try:
        _handler()
    except Exception as error:  # noqa: BLE001  (an ObjC action must not raise)
        log.warning(f"Back failed: {error}")


def make_native_item() -> Any:
    """A ``UIBarButtonItem`` with the system's Back chevron. iOS only."""
    global _target
    from rubicon.objc import SEL  # pyright: ignore[reportMissingImports]
    from toga_iOS.libs import (  # pyright: ignore[reportMissingImports]
        UIBarButtonItem,
        UIImage,
    )

    if _target is None:
        _target = target_class().alloc().init()
    image = UIImage.systemImageNamed_(SYMBOL)
    if image is not None:
        item = UIBarButtonItem.alloc().initWithImage_style_target_action_(
            image, UIBarButtonItemStylePlain, _target, SEL("back:")
        )
    else:  # no SF Symbols: a titled button instead
        item = UIBarButtonItem.alloc().initWithTitle_style_target_action_(
            LABEL, UIBarButtonItemStylePlain, _target, SEL("back:")
        )
    item.accessibilityLabel = LABEL
    return item


_target_class: Any = None


def target_class() -> Any:
    """The Objective-C class whose ``back:`` calls :func:`tapped`. Made once."""
    global _target_class
    if _target_class is None and sys.platform == "ios":
        from rubicon.objc import (  # pyright: ignore[reportMissingImports]
            NSObject,
            objc_method,
        )

        class TogaxBackTarget(  # type: ignore[misc, valid-type, call-arg]
            NSObject, auto_rename=True
        ):
            """Receives the Back button's taps."""

            # No annotations: postponed, rubicon couldn't read them as ObjC
            # types. auto_rename: a second copy of this module (a reload)
            # doesn't clash with the first's class.
            @objc_method
            def back_(self, sender):
                tapped()

        _target_class = TogaxBackTarget
    return _target_class
