"""Plain helpers for the launcher's screens: tab sizes, backups, sharing."""

from __future__ import annotations

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import toga
import togax_jkingok
from togax_jkingok import share

# The app's own Python source, as shipped inside the bundle: this package's
# folder, and the widget package beside it (#323). Sharing it is a backstop to
# the About page's Source link, so anyone can read exactly what is running
# without trusting that link.
APP_SOURCE_DIR = Path(__file__).resolve().parent
SOURCE_DIRS = (APP_SOURCE_DIR, Path(togax_jkingok.__file__).resolve().parent)


def create_source_zip(app: toga.App) -> Path:
    """Zip the app's own Python source (its packages) for sharing or review.

    Everything in the package folders as shipped is included, in sorted order so
    the listing is stable, apart from ``__pycache__``. The file is named with
    the app's version, and written to the cache directory for a transient share.
    """
    name = f"{app.formal_name.lower().replace(' ', '_')}-{app.version}-source.zip"
    app.paths.cache.mkdir(parents=True, exist_ok=True)
    dest = app.paths.cache / name
    with ZipFile(dest, "w", ZIP_DEFLATED, strict_timestamps=False) as archive:
        for source in SOURCE_DIRS:
            for item in sorted(source.rglob("*")):
                relative = item.relative_to(source)
                if item.is_file() and "__pycache__" not in relative.parts:
                    archive.write(item, Path(source.name) / relative)
    return dest


# Where share sheets point, and how they're shown: now togax_jkingok.share's
share_anchor_rect = share.anchor_rect
configure_share_presentation = share.present_as_form_sheet


def open_share_sheet(w: toga.Widget, file_path: Path) -> bool:
    """
    Offers a file to the user's choice of app (togax_jkingok.share).

    The share sheet on iOS and Android (#217), the share menu on macOS, and
    the file manager on other desktops. On Android the file goes out through
    the app's own documents provider (:mod:`android_share`).

    :param w: The widget the share starts from; its window shows the sheet.
    :param file_path: The file to share.
    :returns: False if nothing could be shown.
    """
    android_uri = None
    if sys.platform == "android":
        from java import jclass  # pyright: ignore[reportMissingImports]

        from . import android_share

        def android_uri(path: Path) -> object:
            return android_share.content_uri(jclass, path)

    window = w.window or (w.app.main_window if w.app else None)
    return share.share_file(file_path, window, android_uri=android_uri)


# The same symbols wherever something is copied or shared (Logs, Script)
COPY_SYMBOL, SHARE_SYMBOL = "⧉", "⇪"
# Symbols are small at the default size (as run_with.SYMBOL_SIZE)
SYMBOL_SIZE = 22
# Space each side of a symbol, in place of Android's 24 (in dp)
SYMBOL_PADDING = 8


def narrow_buttons(row: toga.Box) -> toga.Box:
    """Let a row of symbol buttons fit a phone; returns the row.

    Android's buttons are at least 88 dp wide, so five of them are wider than
    a phone and the last goes off its edge. Without that minimum, `flex` shares
    out the width there is. Elsewhere buttons are already as narrow as their
    text.
    """
    if sys.platform != "android":
        return row
    for button in row.children:
        native = button._impl.native
        native.setMinWidth(0)  # the text's minimum, and then the view's
        native.setMinimumWidth(0)
        density = native.getResources().getDisplayMetrics().density
        side = round(SYMBOL_PADDING * density)
        native.setPadding(side, native.getPaddingTop(), side, native.getPaddingBottom())
        button.refresh()  # measured again, now that it can be narrower
    return row
