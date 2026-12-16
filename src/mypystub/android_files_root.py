"""Setup's "Show all folders in Files" switch, on Android only.

The app's documents provider (``AppDocumentsProvider.java``) shows the data
folder (Toga's ``paths.data``, ``files/data``) in the system Files app by
default. With the switch on it shows the whole of the app's files folder
instead: the data folder, the files from before the data folder (#351), and the
app's own folders such as ``chaquopy`` and ``config``.

The choice is kept in the app's SharedPreferences, where the provider, which is
Java, reads it each time Files asks. The root's ID is always ``root``, the
folder shown, so a Files app that remembers it still finds it after a change;
everything below is ``root/<path in the files folder>`` either way. A Files app
that is already open keeps what it read, though, so the switch says a restart
is needed.

`jclass` is Chaquopy's ``java.jclass``, passed in so this is tested on desktop
with stand-ins.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Must match AppDocumentsProvider.PREFS_NAME, SHOW_ALL_KEY and DATA_FOLDER
PREFS_NAME = "files_provider"
SHOW_ALL_KEY = "show_all_folders"
DATA_FOLDER = "data"  # Toga's paths.data on Android is files/data
ROOT_DOCUMENT = "root"  # AppDocumentsProvider.ROOT_DOC_ID: the folder shown
AUTHORITY_SUFFIX = ".documents"  # android:authorities in pyproject.toml
MODE_PRIVATE = 0  # Context.MODE_PRIVATE


def visible_folder(files_dir: Path, show_all: bool) -> Path:
    """The folder the provider shows, and lets other apps reach."""
    return files_dir if show_all else files_dir / DATA_FOLDER


def _activity(jclass: Callable[[str], Any]) -> Any:
    # Briefcase's MainActivity keeps itself in a static field
    return jclass("org.beeware.android.MainActivity").singletonThis


def show_all(jclass: Callable[[str], Any]) -> bool:
    """Whether Files shows all of the app's folders (off by default)."""
    prefs = _activity(jclass).getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
    return bool(prefs.getBoolean(SHOW_ALL_KEY, False))


def set_show_all(jclass: Callable[[str], Any], on: bool) -> None:
    """Save the switch, and tell Files its root has changed.

    The value is committed (written before this returns), so the provider reads
    the new one when Files asks again, straight after the notification.
    """
    activity = _activity(jclass)
    prefs = activity.getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
    prefs.edit().putBoolean(SHOW_ALL_KEY, bool(on)).commit()
    contract = jclass("android.provider.DocumentsContract")
    authority = str(activity.getPackageName()) + AUTHORITY_SUFFIX
    resolver = activity.getContentResolver()
    resolver.notifyChange(contract.buildRootsUri(authority), None)
    resolver.notifyChange(
        contract.buildChildDocumentsUri(authority, ROOT_DOCUMENT), None
    )
    log.info(f"Files shows {'all folders' if on else 'the data folder'}")


def available(platform: str | None = None) -> bool:
    """Whether Setup offers the switch: only on Android.

    iOS and desktop show their own folders in Files and Finder.
    """
    return (platform or sys.platform) == "android"


def _jclass() -> Callable[[str], Any] | None:
    try:
        from java import jclass  # type: ignore[import-not-found]  # Chaquopy
    except ImportError:
        return None
    return jclass


def current() -> bool:
    """The switch as saved, or False where there is no Android to ask.

    A failure to read it is logged, not raised, so Setup still opens.
    """
    jclass = _jclass()
    if jclass is None:
        return False
    try:
        return show_all(jclass)
    except Exception as error:  # noqa: BLE001  (any Java or bridge error)
        log.warning(f"Couldn't read Show all folders in Files: {error}")
        return False


def change(on: bool) -> None:
    """Save the switch on Android; elsewhere there is nothing to change."""
    jclass = _jclass()
    if jclass is not None:
        set_show_all(jclass, on)
