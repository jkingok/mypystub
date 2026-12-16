"""Setup's Android theme: Toga's Material 3, as the system, always light or dark.

Toga 0.6.0 moved its Android widgets to Material 3, which follows the
system's dark mode. Some users want it always light (or dark). Toga's own UI
code and theme are unchanged: the choice is AppCompat's night mode, which the
theme follows.

The choice is applied by MyPyStub's Java class ``ThemeChoice``, which must
read it when the process starts, before Python runs, so it is kept there (in
SharedPreferences), not in launcher.toml. A change that alters what is shown
makes the Activity again, which MyPyStub builds its UI into as it does whenever
Android recreates it. Everything here goes through Chaquopy's ``java`` module,
so it is only available on Android, and in a build that has the Java class.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

log = logging.getLogger(__name__)

JAVA_CLASS = "au.id.jking.mypystub.ThemeChoice"
SYSTEM, LIGHT, DARK = "system", "light", "dark"
# The Setup labels, in the order shown, for each choice
LABELS = {
    SYSTEM: "Match system",
    LIGHT: "Always light",
    DARK: "Always dark",
}


def _java() -> tuple[Any, Any] | None:
    """ThemeChoice and the Activity, or None off Android or in an older build."""
    if sys.platform != "android":
        return None
    try:
        from java import jclass  # type: ignore[import-not-found]  # Chaquopy

        theme = jclass(JAVA_CLASS)
        activity = jclass("org.beeware.android.MainActivity").singletonThis
    except Exception:  # noqa: BLE001  # Chaquopy raises its own ClassNotFound
        log.warning("No %s in this build: the theme can't be chosen", JAVA_CLASS)
        return None
    return theme, activity


def available() -> bool:
    """Whether the theme can be chosen here: Android, with ThemeChoice built in."""
    return _java() is not None


def current() -> str:
    """The saved choice; SYSTEM where there is none to make."""
    java = _java()
    if java is None:
        return SYSTEM
    theme, activity = java
    choice = str(theme.get(activity))
    return choice if choice in LABELS else SYSTEM


def choose(choice: str) -> bool:
    """Save `choice` and show it: the Activity is made again if it looks different.

    Returns whether it was a change. An unknown choice raises ValueError.
    """
    if choice not in LABELS:
        raise ValueError(f"Unknown Android theme: {choice!r}")
    java = _java()
    if java is None or choice == current():
        return False
    theme, activity = java
    log.info("Android theme: %s", choice)
    theme.set(activity, choice)
    return True
