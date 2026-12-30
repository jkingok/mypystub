"""Updates to what New › From Internet added: offered when it is run.

A run of such a thing (see :mod:`origins`) first asks its source for a newer
version, for a few seconds at most: offline, or on any problem, the copy that
is here runs as usual. If there is a newer one the user chooses; No is
remembered for that version. Setup's From the internet section looks on demand.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any

import httpx2

from . import origin_fetch, origins, row_info
from .run_origin import OriginSection
from .ui_backup_limits import BackupLimitsMixin
from .ui_rowsettings import RowSettingsMixin

log = logging.getLogger(__name__)

LAUNCH_CHECK_SECONDS = 6.0  # how long a run waits to hear about a newer version
NAMES_SHOWN = 3


@dataclass
class Followed:
    """Something in Documents that has an origin."""

    path: Path
    key: PurePosixPath  # its path in Documents
    origin: origins.Origin


def local_changes(plan: origins.Plan) -> str:
    """What the question says about files changed on this device."""

    def listed(names: list[str]) -> str:
        shown = ", ".join(name or "it" for name in names[:NAMES_SHOWN])
        more = len(names) - NAMES_SHOWN
        return f"{shown} and {more} more" if more > 0 else shown

    lines = []
    if plan.replaced == [""]:
        lines.append("You changed this copy, and the new version replaces it.")
    elif plan.replaced:
        lines.append(
            f"The new version replaces your changes to {listed(plan.replaced)}."
        )
    if plan.kept:
        lines.append(f"Your own {listed(plan.kept)} stays as it is.")
    return "".join(f" {line}" for line in lines)


class UpdatesMixin(RowSettingsMixin, BackupLimitsMixin):
    """Finds newer versions of what came from the internet, and installs them."""

    def origin_store(self) -> origins.Store:
        """What is followed, read from beside launcher.toml."""
        path = self.settings.config_file.with_name(origins.STORE_NAME)
        return origins.Store(path)

    def origin_client(self) -> httpx2.Client:
        """The client that asks the internet (replaced in tests)."""
        return httpx2.Client(timeout=15.0)

    async def online(self, work: Callable[..., Any], *args: Any) -> Any:
        """Run `work(client, *args)` off the loop."""

        def call() -> Any:
            with self.origin_client() as client:
                return work(client, *args)

        return await asyncio.to_thread(call)

    def origin_scratch(self) -> tempfile.TemporaryDirectory[str]:
        """A folder for one check or download, in the cache."""
        cache = Path(self.app.paths.cache)
        cache.mkdir(parents=True, exist_ok=True)
        return tempfile.TemporaryDirectory(
            dir=cache, prefix="origin_", ignore_cleanup_errors=True
        )

    def followed(self, path: Path | None) -> Followed | None:
        """What `path` (or a folder it is in) follows, or None."""
        if path is None:
            return None
        root = self.category_dirs()["Documents"].resolve()
        try:
            relative = PurePosixPath(path.resolve().relative_to(root).as_posix())
        except ValueError:
            return None
        found = self.origin_store().find(relative)
        if found is None:
            return None
        key, origin = found
        return Followed(root / key, key, origin)

    def origin_section(self, row: Any) -> OriginSection | None:
        """The Setup section for a row that itself came from the internet."""
        path = self.row_path(row)
        found = self.followed(path)
        if path is None or found is None or found.path != path.resolve():
            return None

        async def check() -> None:
            await self.check_now(found.path)

        return OriginSection(
            found.key, self.origin_store, ask=self.ask, tell=self.tell, on_check=check
        )

    async def check_now(self, path: Path) -> None:
        """Setup's Check now: say what was found, and offer it."""
        found = self.followed(path)
        if found is None:
            return
        name = found.key.name
        with self.origin_scratch() as scratch:
            try:
                release = await self.online(
                    origin_fetch.newer, found.origin, Path(scratch)
                )
                if release is None:
                    await self.info(f"{name} is the newest version.", "Up to date")
                    return
                if await self.offer(found, release, Path(scratch), "Not now"):
                    await self.info(f"{name} is updated.", "Updated")
            except (origins.OriginProblem, OSError) as error:
                await self.error(f"Couldn't update {name}: {error}", "Update")

    async def offer_update(self, row: Any, show: bool = True) -> Any | None:
        """Before `row` runs, offer a newer version of it; the row to run.

        That is `row` itself unless it was updated: then it is read again from
        the new files, and None if they no longer have it. `show` shows the
        check in the Script tab, where a run is about to be anyway.
        """
        found = self.followed(self.row_path(row))
        if found is None or not found.origin.check or found.origin.target.pinned:
            return row
        name = found.key.name
        if show:
            self.tabs.current_tab = "Script"
            self.script_activity.style.display = "pack"
            self.script_activity.update(f"Checking for a newer {name}")
        with self.origin_scratch() as scratch:
            try:
                release = await asyncio.wait_for(
                    self.online(origin_fetch.newer, found.origin, Path(scratch)),
                    LAUNCH_CHECK_SECONDS,
                )
            except (origins.OriginProblem, OSError) as error:  # TimeoutError too
                log.info(f"No update check for {name}: {error or 'it took too long'}")
                return row
            if release is None or release.version == found.origin.skipped:
                return row
            key = self.row_key(row)
            if show:
                self.script_activity.update(f"Getting the newer {name}")
            try:
                if not await self.offer(found, release, Path(scratch), "No"):
                    self.origin_store().change(found.key, skipped=release.version)
                    return row
            except (origins.OriginProblem, OSError) as error:
                await self.error(
                    f"Couldn't update {name}, so the copy here runs: {error}", "Update"
                )
                return row
        updated = self.updated_row(key)
        if updated is None:
            await self.info(
                f"{name} is updated, but what you ran isn't in the new version.",
                "Updated",
            )
        return updated

    def updated_row(self, key: str) -> Any | None:
        """The row saved under `key`, as the files now are."""
        for row in self.script_list.data:
            kind = row_info.row_type(row)
            opens = row_info.runnable(kind) or kind == "web"
            if opens and self.row_key(row) == key:
                return row
        return self.row_for_key(key)

    async def offer(
        self, found: Followed, release: origin_fetch.Release, scratch: Path, no: str
    ) -> bool:
        """Ask whether to update to `release`, and do it; whether it was done."""
        origin, path = found.origin, found.path
        new = await self.online(origin_fetch.fetch, origin.target, release, scratch)
        if new.is_dir() != path.is_dir():
            raise origins.OriginProblem("It has changed between a file and a folder.")

        def compare() -> tuple[dict[str, str], origins.Plan]:
            arriving = origins.file_hashes(new)
            here = origins.file_hashes(path)
            return arriving, origins.plan_update(here, origin.files, arriving)

        files, plan = await asyncio.to_thread(compare)
        later = (
            "No keeps your copy, and doesn't ask about this version again."
            if no == "No"
            else ""
        )
        if not await self.ask(
            "Update available",
            f"{found.key.name} has a newer version: {origin.short_version} → "
            f"{origins.short(origin.kind, release.version)}. Update it?"
            f"{local_changes(plan)} The version here is kept as a backup. "
            f"{later}".rstrip(),
        ):
            return False
        await asyncio.to_thread(origins.install, path, new, origin.files)
        self.prune_backups(path)
        self.origin_store().put(
            found.key,
            replace(
                origin,
                version=release.version,
                etag=release.etag,
                files=files,
                skipped="",
            ),
        )
        self.reload_menu(self.script_list)
        return True
