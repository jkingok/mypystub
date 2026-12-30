"""Setup's limits on backup versions, and applying them (see :mod:`backup_limits`)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import toga
from togax_jkingok import LabelledSelection

from . import backup_limits
from .backup_limits import COUNT_CHOICES, DAYS_CHOICES, choices_with
from .errors import guarded
from .ui_base import PrototypeBase


class BackupLimitsMixin(PrototypeBase):
    """How many backup versions are kept, and for how long."""

    @property
    def backup_limits(self) -> backup_limits.Limits:
        """The limits saved in launcher.toml; none unless they were chosen."""
        return backup_limits.Limits(
            self.settings.get_limit(backup_limits.MAX_COUNT_SETTING),
            self.settings.get_limit(backup_limits.MAX_DAYS_SETTING),
        )

    def prune_backups(self, item: Path) -> None:
        """Apply the limits to `item`, which has just got a new backup."""
        backup_limits.prune(item, self.backup_limits, datetime.now())

    async def prune_all_backups(self) -> None:
        """Apply the limits to all of Documents, off the event loop."""
        if limits := self.backup_limits:
            await asyncio.to_thread(
                backup_limits.prune_all, Path(self.data_path), limits, datetime.now()
            )

    def backup_limit_rows(self) -> list[toga.Widget]:
        """Setup's two choices: how many versions to keep, and for how long."""
        limits = self.backup_limits
        rows: list[toga.Widget] = []
        for label, choices, value, handler in (
            (
                "Versions to keep",
                COUNT_CHOICES,
                limits.max_count,
                self.handle_backup_count_change,
            ),
            (
                "Keep versions for",
                DAYS_CHOICES,
                limits.max_days,
                self.handle_backup_days_change,
            ),
        ):
            offered = choices_with(choices, value)
            row = LabelledSelection(
                label,
                items=list(offered),
                value=next(text for text, n in offered.items() if n == value),
                on_change=handler,
            )
            row.style.margin = (4, 8)
            rows.append(row)
        return rows

    @guarded
    def handle_backup_count_change(self, widget: toga.Selection, **kwargs: Any) -> None:
        """Save the most versions to keep; it applies from the next backup."""
        self.save_limit(backup_limits.MAX_COUNT_SETTING, COUNT_CHOICES, widget.value)

    @guarded
    def handle_backup_days_change(self, widget: toga.Selection, **kwargs: Any) -> None:
        """Save how long versions are kept; it applies from the next backup."""
        self.save_limit(backup_limits.MAX_DAYS_SETTING, DAYS_CHOICES, widget.value)

    def save_limit(
        self, setting: str, choices: dict[str, int | None], chosen: object
    ) -> None:
        """Save the limit `chosen` stands for (a hand-edited one is its number)."""
        text = str(chosen)
        self.settings.set_limit(
            setting, choices[text] if text in choices else int(text)
        )
