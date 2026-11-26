"""One data folder on every platform, linked to the older Documents (#351).

The List shows ``app.paths.data``, which is the same folder as Documents on iOS
and a different one elsewhere: a ``data`` folder inside the app's files on
Android, and a folder in ``~/Library`` on macOS. Where the old place differs,
the data folder holds one link, ``Documents``, to the highest old folder, so
everything below it stays reachable. Nothing is moved.

On Android the old folder is the app's files folder, which also holds the app's
own folders; those are hidden from the List, and so is the data folder itself,
which the link would otherwise lead back to. On macOS the old folder is the
user's own Documents, so only the launcher's own files are hidden there.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)

LINK_NAME = "Documents"
# Folders the app keeps in its files on Android; hidden from the List
ANDROID_INTERNAL = frozenset({"chaquopy", "config", "log", "data"})
# Files the launcher wrote into Documents before the data folder (#351)
MACOS_INTERNAL = frozenset({"app_runtime.log", "README"})


def legacy_root(platform: str, data: Path, home: Path) -> Path | None:
    """The older Documents folder the data folder links to, or None if it's the same.

    On iOS the data folder already is Documents. On Android it is ``files/data``,
    so the old folder is ``files``. On macOS it is the user's ``~/Documents``.
    """
    if platform == "android":
        return data.parent if data.name == "data" else None
    if platform == "darwin":
        return home / "Documents"
    return None


def hidden_names(platform: str, folder: Path, legacy: Path | None) -> frozenset[str]:
    """The names the List hides in `folder`: the app's own, inside the old folder."""
    if legacy is None or folder.resolve() != legacy.resolve():
        return frozenset()
    if platform == "android":
        return ANDROID_INTERNAL
    if platform == "darwin":
        return MACOS_INTERNAL
    return frozenset()


def hidden_in_link(platform: str, folder: Path) -> frozenset[str]:
    """The names hidden in `folder` when it is the data folder's link (#358).

    Counts of a linked folder's contents (its row's summary) skip what the List
    hides there, so the numbers match what the List shows.
    """
    if folder.name != LINK_NAME or not folder.is_symlink():
        return frozenset()
    return hidden_names(platform, folder, folder.resolve())


def ensure_link(data: Path, legacy: Path | None) -> bool:
    """Make ``data/Documents`` a link to `legacy`, if there's nothing there yet.

    Returns True when a link is in place afterwards. A link that exists is left
    alone, and a failure (no symbolic links here) is logged, not raised: the
    List then shows only the data folder.
    """
    if legacy is None or not legacy.is_dir():
        return False
    link = data / LINK_NAME
    if link.is_symlink() or link.exists():
        return link.is_symlink()
    try:
        data.mkdir(parents=True, exist_ok=True)
        os.symlink(legacy, link, target_is_directory=True)
    except OSError as error:
        log.warning(f"Couldn't link {link} to {legacy}: {error}")
        return False
    return True
