"""Scrolling a multi-line text box to its end, where Toga's own can fail.

- **Android:** Toga only moves the text cursor to the end, and relies on Android
  scrolling to a cursor that has *moved*. Once it's there (as after the Logs
  tab opens), dragging the text doesn't move it, so asking again does nothing.
  ``scroll_to_top`` is the same. :func:`use_text_scroll` registers a version
  with Toga (``toga.register_impl``) that also scrolls to the place, for the
  launcher and scripts alike.
- **iOS:** UIKit estimates the height of long text, and corrects it while
  scrolling, so a jump can stop short of the end and do nothing when asked
  again. :func:`go_to_bottom` moves the one box it's given to TextKit 1,
  UIKit's older text engine, which measures all of the text. That is slow for
  text that grows a line at a time (four times slower at 600 lines), so it's
  only for the log, which is set once and then scrolled.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import toga

log = logging.getLogger(__name__)

# Each jump on iOS can correct the estimated height, which moves the end; it
# settles in a few
IOS_JUMPS = 10

_registered = False


def use_text_scroll() -> bool:
    """Register the Android MultilineTextInput, if it can be; False off Android.

    Call it before the app makes its first MultilineTextInput.
    """
    global _registered
    if sys.platform != "android":
        return False
    if not _registered:  # asked again in the same process: already in place
        try:
            define()
        except (ImportError, AttributeError) as error:
            log.warning(f"Scrolling a text box to its end may do nothing: {error}")
            return False
        _registered = True
    return True


def define() -> type:
    """Define, and so register, the Android MultilineTextInput."""
    from toga_android.widgets import multilinetextinput  # pyright: ignore

    @toga.register_impl("MultilineTextInput")
    class ScrollingTextInput(multilinetextinput.MultilineTextInput):  # type: ignore[misc, valid-type, name-defined]
        """Toga's MultilineTextInput, scrolling even if the cursor doesn't move."""

        def scroll_to_bottom(self) -> None:
            super().scroll_to_bottom()
            self.native.bringPointIntoView(self.native.length())

        def scroll_to_top(self) -> None:
            super().scroll_to_top()
            self.native.bringPointIntoView(0)

    return ScrollingTextInput


def go_to_bottom(box: toga.MultilineTextInput) -> None:
    """Show the last line of `box`, whose text is set whole, not line by line."""
    if sys.platform == "ios":
        _ios_go_to_bottom(box._impl.native)
    else:
        box.scroll_to_bottom()


def _ios_go_to_bottom(native: Any) -> None:
    """Jump a UITextView to the end of its text, all of it measured."""
    from rubicon.objc import NSPoint  # pyright: ignore

    # Asking for layoutManager is what moves the view to TextKit 1, for good
    native.layoutManager.allowsNonContiguousLayout = False
    for _ in range(IOS_JUMPS):
        native.layoutIfNeeded()  # corrects the height for what shows now
        inset = native.adjustedContentInset
        height = native.contentSize.height + inset.bottom
        end = max(-inset.top, height - native.bounds.size.height)
        if abs(native.contentOffset.y - end) < 1:
            break
        native.setContentOffset(NSPoint(0, end), animated=False)
