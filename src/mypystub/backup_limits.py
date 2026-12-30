"""How many backup versions to keep, and for how long.

Replacing a script, zipapp or project keeps what was there as a backup (see
:mod:`versions`). Setup can limit those per item, by number and by age; without
a limit, all are kept. A backup goes when it is over either limit, but **the
newest one is never removed**, however old it is.

Limits are applied to an item just after it gets a new backup, and to all of
Documents when the app starts. Choosing a limit deletes nothing there and then,
so a wrong choice can be put right. Backups of something that has since been
deleted are left alone: they may be all that is left of it.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from . import scan, versions, webapps

log = logging.getLogger(__name__)

MAX_COUNT_SETTING = "backup_max_count"  # launcher.toml: versions kept per item
MAX_DAYS_SETTING = "backup_max_days"  # launcher.toml: days a version is kept

NO_LIMIT = "No limit"
COUNT_CHOICES = {NO_LIMIT: None, "1": 1, "3": 3, "5": 5, "10": 10, "20": 20}
DAYS_CHOICES = {
    NO_LIMIT: None,
    "1 week": 7,
    "1 month": 30,
    "3 months": 90,
    "6 months": 180,
    "1 year": 365,
}


@dataclass(frozen=True)
class Limits:
    """The most versions to keep of each item, and for how many days."""

    max_count: int | None = None
    max_days: int | None = None

    def __bool__(self) -> bool:
        """Whether there is any limit."""
        return self.max_count is not None or self.max_days is not None


def choices_with(
    choices: dict[str, int | None], value: int | None
) -> dict[str, int | None]:
    """`choices`, plus `value` if launcher.toml was edited to another number."""
    if value in choices.values():
        return choices
    return {**choices, str(value): value}


def over_limit(
    backups: list[versions.Backup], limits: Limits, now: datetime
) -> list[versions.Backup]:
    """Which of one item's `backups` (newest first) to remove; never the newest."""
    kept = len(backups) if limits.max_count is None else max(limits.max_count, 1)
    oldest = None
    if limits.max_days is not None:
        try:
            oldest = now - timedelta(days=limits.max_days)
        except OverflowError:  # an age longer than the calendar: no limit
            pass
    return [
        backup
        for index, backup in enumerate(backups)
        if index > 0
        and (index >= kept or (oldest is not None and backup.when < oldest))
    ]


def prune(item: Path, limits: Limits, now: datetime) -> list[Path]:
    """Remove `item`'s backups that are over the limits; return what went.

    One that can't be removed is logged and left for the next time.
    """
    if not limits:
        return []
    removed = []
    for backup in over_limit(versions.list_backups(item), limits, now):
        try:
            versions.delete(backup.path)
        except OSError as error:
            log.warning(f"Couldn't remove the old backup {backup.path}: {error}")
            continue
        removed.append(backup.path)
    if removed:
        log.info(f"Removed {len(removed)} old backups of {item.name}")
    return removed


def _folders(root: Path) -> Iterator[Path]:
    """`root` and the folders the list can open in it, not inside projects."""
    yield root
    for child in sorted(root.iterdir()):
        if (
            child.is_dir()
            and not child.is_symlink()
            and not child.name.startswith(".")
            and child.name != versions.BACKUPS
            and child.name not in scan.SKIPPED_FOLDERS
            and not scan.is_hidden_folder(child)
            and not (child / "pyproject.toml").exists()
            and not webapps.is_web_folder(child)
        ):
            yield from _folders(child)


def prune_all(documents: Path, limits: Limits, now: datetime) -> list[Path]:
    """Apply the limits to everything in `documents` that is still there."""
    if not limits:
        return []
    removed: list[Path] = []
    try:
        for folder in _folders(documents):
            if not (folder / versions.BACKUPS).is_dir():
                continue
            for item in sorted(folder.iterdir()):
                if item.name != versions.BACKUPS and not item.name.startswith("."):
                    removed += prune(item, limits, now)
    except OSError as error:
        log.warning(f"Couldn't look for old backups: {error}")
    return removed
