"""Open the Files app at one of this app's folders (#181).

On iOS the ``shareddocuments://`` scheme, followed by a folder's path, opens
Files at that folder. It works because the app shares its Documents folder
(``UIFileSharingEnabled`` and ``LSSupportsOpeningDocumentsInPlace``). A device
test found the plain path works, as does the folder as a ``file://`` URL, and
that the scheme alone only opens Files wherever it was last.

On Android the app's documents live in private storage, which no other app can
open by path. They are shown through the app's own DocumentsProvider
(``assets/android/java/.../AppDocumentsProvider.java``), so the button asks the
system Files browser to open the provider's root, and, where nothing handles
that, opens the system file picker at it instead (#214).

The URL is built here, free of Toga, so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

from . import android_files_root
from .android_files_root import AUTHORITY_SUFFIX, ROOT_DOCUMENT

log = logging.getLogger(__name__)

SCHEME = "shareddocuments://"

# The provider's authority is the app's ID plus AUTHORITY_SUFFIX, so installs
# of the app under different names don't clash. Must match android:authorities
# in pyproject.toml and AppDocumentsProvider.authority()
ANDROID_ROOT_ID = "documents"  # AppDocumentsProvider.ROOT_ID
ANDROID_ROOT_DOCUMENT = ROOT_DOCUMENT  # AppDocumentsProvider.ROOT_DOC_ID
# DocumentsContract.Root.MIME_TYPE_ITEM: "this URI is a root, open it to browse"
ANDROID_ROOT_MIME = "vnd.android.document/root"


def files_url(folder: Path) -> str:
    """The URL that opens the Files app at `folder`."""
    return SCHEME + quote(str(folder))


def ios_files_url(folder: Path) -> str:
    """The URL for `folder` on iOS, with its links resolved (#384).

    Files only recognises the path in its real form. On a device,
    ``/var`` is a link to ``/private/var``: the app's Documents as the
    system reports it (``/var/mobile/...``, Toga's ``paths.data`` since
    #358) wasn't recognised, and Files just came to the front. The home
    folder Python used before, ``~/Documents``, was already the
    ``/private/var/mobile/...`` form.
    """
    return files_url(folder.resolve())


def open_android_files(jclass: Callable[[str], Any]) -> bool:
    """Open the app's documents in the system Files browser on Android.

    `jclass` is Chaquopy's ``java.jclass``, passed in so this can be tested with
    stand-ins. First a view of the provider's root, which the system Files app
    handles; if nothing does, the system file picker opened at the root, where
    the files can be browsed, opened and shared too, at the data folder or the
    files folder, as Setup's "Show all folders in Files" says. False if neither
    started.
    """
    # Briefcase's MainActivity keeps itself in a static field
    activity = jclass("org.beeware.android.MainActivity").singletonThis
    intent_class = jclass("android.content.Intent")
    contract = jclass("android.provider.DocumentsContract")

    authority = activity.getPackageName() + AUTHORITY_SUFFIX
    view = intent_class(intent_class.ACTION_VIEW)
    view.setDataAndType(
        contract.buildRootUri(authority, ANDROID_ROOT_ID), ANDROID_ROOT_MIME
    )
    view.addFlags(intent_class.FLAG_GRANT_READ_URI_PERMISSION)
    try:
        activity.startActivity(view)
        return True
    except Exception as error:  # noqa: BLE001  (ActivityNotFoundException, ...)
        log.warning(f"Viewing the documents root failed ({error}); opening the picker")

    pick = intent_class(intent_class.ACTION_OPEN_DOCUMENT)
    pick.addCategory(intent_class.CATEGORY_OPENABLE)
    pick.setType("*/*")
    pick.putExtra(
        contract.EXTRA_INITIAL_URI,
        contract.buildDocumentUri(
            authority,
            android_files_root.root_document(android_files_root.show_all(jclass)),
        ),
    )
    try:
        activity.startActivity(pick)
        return True
    except Exception as error:  # noqa: BLE001
        log.warning(f"Opening the file picker failed: {error}")
        return False


def open_in_files(folder: Path) -> bool:
    """Open `folder` in the Files app, or the system's file browser elsewhere.

    Returns False if it couldn't be opened. On iOS this must be called on the
    main thread, as button handlers are. On Android `folder` is always the app's
    documents folder, which is what its provider shows.
    """
    if sys.platform == "android":
        try:
            from java import jclass  # type: ignore[import-not-found]  # Chaquopy
        except ImportError:
            return False
        return open_android_files(jclass)
    if sys.platform == "ios":
        from toga_iOS.libs import NSURL  # pyright: ignore[reportMissingImports]

        from .bridge import shared_application

        text = ios_files_url(folder)
        log.info(f"Opening Files at {text}")
        url = NSURL.URLWithString_(text)
        shared_application().openURL_options_completionHandler_(url, {}, None)
        return True
    if sys.platform == "darwin":
        if open_in_finder(folder):
            return True
        # Finder shows a folder given to `open`; explicit, rather than a browser
        return subprocess.run(["open", str(folder)], check=False).returncode == 0
    return bool(webbrowser.open(folder.as_uri()))


def open_in_finder(folder: Path) -> bool:
    """Ask Finder to show `folder` through NSWorkspace, as a Mac app should.

    No child process is started, so this also works in the App Store build's
    sandbox, where the data folder is inside the app's container. False if
    AppKit isn't there (a desktop run without toga-cocoa) or it refused.
    """
    try:
        from toga_cocoa.libs import (  # pyright: ignore[reportMissingImports]
            NSURL,
            NSWorkspace,
        )
    except ImportError:
        return False
    url = NSURL.fileURLWithPath_isDirectory_(str(folder), True)
    return bool(NSWorkspace.sharedWorkspace.openURL_(url))
