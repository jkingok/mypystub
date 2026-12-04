"""What other apps send this app: files and folders.

On iOS an app shows up in another app's Share Sheet, and in Files' Share and
Open In, for the document types its ``Info.plist`` declares
(``CFBundleDocumentTypes``). iOS then opens the app with the item's file URL.
Text has no file, so the Share Sheet offers it only to apps with a share
extension; its Copy action, then Paste, covers text instead.

Toga's iOS scene delegate passes those URLs to the main window's
``uikit_scene_openURLContexts`` hook, or, when they launch the app, to the
connection options of ``uikit_scene_willConnectToSession_options``. The main
window that :mod:`togax_jkingok.scene_window` registers hands each one here:
a file or folder is copied into the app's cache (it may be another app's, open
only for a moment), then given to the handler set with :func:`on_receive`.

What arrives before a handler is set (the app was launched to open it) is
kept, and delivered as soon as one is. Elsewhere nothing arrives yet.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .clipboard import File, Text

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Folder:
    """A folder sent to the app, copied to `path`."""

    path: Path


# Text arrives from no platform yet (Android's EXTRA_TEXT will, #394); an app
# can also pass what Paste reads through the same handling
Received = Text | File | Folder
Handler = Callable[[Received], object]

_handler: Handler | None = None
_pending: list[Received] = []


def on_receive(handler: Handler | None) -> None:
    """Call `handler` with each item sent to the app (None: keep them instead).

    Anything kept until now is handed to it at once, oldest first. The
    handler is called on the event loop's thread and should return quickly:
    start a task for anything that waits on the user.
    """
    global _handler
    _handler = handler
    while _handler is not None and _pending:
        _handler(_pending.pop(0))


def has_pending() -> bool:
    """Whether items are waiting for a handler (the app was launched to open one)."""
    return bool(_pending)


def receive(item: Received) -> None:
    """Hand `item` to the handler, or keep it until there is one."""
    log.debug("Received %s", item)
    if _handler is None:
        _pending.append(item)
    else:
        _handler(item)


def path_from_url(url: str) -> Path | None:
    """The local path of a ``file:`` URL, or None for any other URL."""
    parts = urlsplit(url)
    if parts.scheme != "file":
        return None
    return Path(unquote(parts.path))


def copy_in(source: Path, into: Path) -> File | Folder:
    """Copy the file or folder `source` into a new folder in `into`.

    Each item gets a folder of its own, so two sent together can share a
    name. The copy keeps the item's name. Raises OSError if it can't be read.
    """
    into.mkdir(parents=True, exist_ok=True)
    holder = Path(tempfile.mkdtemp(dir=into))
    target = holder / source.name
    if source.is_dir():
        shutil.copytree(source, target)
        return Folder(target)
    shutil.copy2(source, target)
    return File(target)


def item_for_url(url: str, into: Path) -> Received | None:
    """What `url` sends: a copy of its file or folder, or None if not a file URL."""
    path = path_from_url(url)
    return None if path is None else copy_in(path, into)
