"""iOS's Inbox, which the List doesn't show.

iOS puts what's shared to the app in ``Documents/Inbox`` for a moment (see
``togax_jkingok.incoming``, which reads and empties it). It makes the folder
itself and an app can't write there, so the marker file that hides the Skills
folder (:mod:`skills_folder`) can't be used: this one is hidden by its path.
Only that folder is: a folder called Inbox anywhere else is the user's own.

Kept free of Toga imports, so it can be unit tested on desktop.
"""

from __future__ import annotations

from pathlib import Path

NAME = "Inbox"

_hidden: Path | None = None


def hide_in(documents: Path, platform: str) -> None:
    """Hide the Inbox of `documents`, the app's own Documents, if on iOS."""
    global _hidden
    _hidden = (documents / NAME).resolve() if platform == "ios" else None


def is_hidden(folder: Path) -> bool:
    """Whether `folder` is the Inbox iOS makes, which the List leaves out."""
    return _hidden is not None and folder.name == NAME and folder.resolve() == _hidden
