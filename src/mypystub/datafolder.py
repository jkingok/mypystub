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

The data folder also gets a ``README.txt`` when it has no README, so the
Files app shows the folder even before anything is put in it (iOS hides an
empty one). Versions before #358 wrote ``README``, without an extension, to
the old place; on Android that is the files folder, outside the data folder
now, so it is moved in and given the ``.txt`` it needs there.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
from pathlib import Path

from .row_info import find_readme

log = logging.getLogger(__name__)

LINK_NAME = "Documents"
README_NAME = "README.txt"
OLD_README = "README"  # what versions before #358 wrote, beside the app's files
README_TEXT = (
    "This is MyPyStub's Documents folder. Put Python scripts, projects,"
    " zipapps or web apps here, and they're listed in the app.\n"
)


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


def ensure_readme(data: Path, old: Path | None = None) -> Path | None:
    """Give the data folder a README if it has none; return the one made.

    `old` is the folder older versions wrote ``README`` to, if it isn't the
    data folder (Android's files folder): that file is moved in as
    ``README.txt``. Otherwise a new one is written. A folder that has a README
    already, of any name the List knows, is left alone. Failures are logged.
    """
    if find_readme(data) is not None:
        return None
    readme = data / README_NAME
    try:
        data.mkdir(parents=True, exist_ok=True)
        previous = old / OLD_README if old is not None else None
        if previous is not None and previous.is_file():
            previous.replace(readme)
            log.info(f"Moved {previous} to {readme}")
        else:
            readme.write_text(README_TEXT, encoding="utf-8")
    except OSError as error:
        log.warning(f"Couldn't make {readme}: {error}")
        return None
    return readme
