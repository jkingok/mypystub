"""The data folder, and taking away the ``Documents`` link older versions made.

The List shows ``app.paths.data``, which is the same folder as Documents on iOS
and a different one elsewhere: a ``data`` folder inside the app's files on
Android, and a folder in ``~/Library`` on macOS.

Versions from #351 put a link in the data folder, ``Documents``, to the older
place. It confused people, and on Android 16 and later the system Files app
followed it round in a circle (the provider showed the app's files, which hold
the data folder, which held the link back). The link is now removed at startup;
nothing it pointed to is touched. On Android, Setup's "Show all folders in
Files" switch (see :mod:`android_files_root`) reaches the older files instead.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger(__name__)

LINK_NAME = "Documents"


def remove_link(data: Path) -> bool:
    """Remove the ``Documents`` link from the data folder, if there is one.

    Only a symbolic link is removed, never what it points to, and never a real
    folder of that name. Returns True when a link was removed; a failure is
    logged, not raised.
    """
    link = data / LINK_NAME
    if not link.is_symlink():
        return False
    try:
        link.unlink()
    except OSError as error:
        log.warning(f"Couldn't remove the old link {link}: {error}")
        return False
    log.info(f"Removed the old link {link}")
    return True
