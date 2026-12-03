"""Android: tint the launcher's black line-art list icons with the text colour.

Toga's Android ``DetailedList`` draws a row's icon as it is, while
``OptionContainer`` (Material's bottom navigation) tints its icons. With a dark
Material 3 theme, black icons in a list all but vanish. This recolours an
icon's bitmap with the theme's primary text colour, which the row's title also
uses, so the icons follow light and dark mode like the text, as on iOS.

The colour is read when the icon is made: a list loaded before a switch of
appearance keeps its old colour until it is loaded again.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


def text_color(activity: Any) -> int:
    """The theme's primary text colour (``textColorPrimary``) as an ARGB int."""
    from android import R  # type: ignore[import-not-found]  # Chaquopy
    from android.util import TypedValue  # type: ignore[import-not-found]

    value = TypedValue()
    activity.getTheme().resolveAttribute(R.attr.textColorPrimary, value, True)
    if value.resourceId:
        # A colour state list (Material 3's is one); its default is the
        # enabled colour. The activity's theme resolves its attributes.
        return activity.getColorStateList(value.resourceId).getDefaultColor()
    return value.data


def tinted(bitmap: Any, color: int) -> Any:
    """A copy of `bitmap` with every pixel `color`, keeping each pixel's alpha."""
    from android.graphics import (  # type: ignore[import-not-found]
        Bitmap,
        Canvas,
        Paint,
        PorterDuff,
        PorterDuffColorFilter,
    )

    out = Bitmap.createBitmap(
        bitmap.getWidth(), bitmap.getHeight(), Bitmap.Config.ARGB_8888
    )
    paint = Paint()
    paint.setColorFilter(PorterDuffColorFilter(color, PorterDuff.Mode.SRC_IN))
    Canvas(out).drawBitmap(bitmap, 0.0, 0.0, paint)
    return out


def tint_image(image: Any, activity: Any) -> None:
    """Recolour a Toga ``Image`` (its Android bitmap) with the text colour.

    Leaves the image as it was, and logs why, if Android refuses.
    """
    try:
        image._impl.native = tinted(image._impl.native, text_color(activity))
    except Exception as e:  # noqa: BLE001  (a Java exception, as Chaquopy raises it)
        log.warning(f"Couldn't tint a list icon: {e}")
