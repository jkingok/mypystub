"""New › From Internet: add a project or script from a URL, and follow it.

The URL can be typed, or pasted or shared to the app as text (a lone URL opens
this screen filled in, see :meth:`InternetMixin.preview_item`). What it points
at is downloaded and previewed as Paste does; Add puts it in the folder being
browsed and remembers the URL, for :mod:`ui_updates` to look for newer versions.
"""

from __future__ import annotations

import asyncio
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import toga
from togax_jkingok import LabelledActivity, clipboard, incoming

from . import folders, origin_fetch, origins
from .errors import guarded
from .info_pages import escape
from .ui_paste import PasteMixin
from .ui_updates import UpdatesMixin

TITLE = "New from Internet"
# Text that is an address and nothing else: a name on its own could be anything
LONE_URL = re.compile(
    r"\s*(?:[A-Za-z0-9._-]+\s*@\s*)?(?:git\+)?(?:https?|ssh)://\S+\s*",
    re.IGNORECASE,
)


def is_url(text: str) -> bool:
    """Whether `text` is one web or git address, and nothing else."""
    return LONE_URL.fullmatch(text) is not None


@dataclass
class Arrival:
    """Something downloaded, waiting for Add or Cancel."""

    target: origins.Target
    release: origin_fetch.Release
    path: Path
    item: Path  # where Add puts it


def item_name(target: origins.Target, path: Path, typed: str) -> str:
    """The name in Documents for `path`: what was typed, else the target's own.

    A file keeps its extension. Raises OriginProblem if it can't be used.
    """
    suffix = "" if path.is_dir() else path.suffix
    name = folders.clean_foldername(typed) or folders.clean_foldername(target.name)
    if suffix and name.lower().endswith(suffix.lower()):
        name = name[: -len(suffix)]
    if problem := folders.folder_name_problem(name):
        raise origins.OriginProblem(problem)
    return name + suffix


class InternetMixin(UpdatesMixin, PasteMixin):
    """The From Internet screen, its preview, and Add."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        self.internet_url: toga.TextInput | None = None  # while its screen is open
        self.internet_name: toga.TextInput | None = None
        self.internet_button: toga.Button | None = None
        self.internet_activity = LabelledActivity(display="none", margin=(4, 0))
        self.arrival: Arrival | None = None
        self._arrival_folder: tempfile.TemporaryDirectory[str] | None = None

    def preview_item(self, item: incoming.Received, shared: bool = False) -> None:
        """As Paste does, but a lone URL opens From Internet and is looked up."""
        if not (isinstance(item, clipboard.Text) and is_url(item.text)):
            super().preview_item(item, shared)
            return
        self.go_to_item_folder()
        if self.tabs is not None:
            self.tabs.current_tab = "List"
        self.open_internet(item.text.strip())
        asyncio.ensure_future(self.find_on_internet())

    def busy_for_shared(self) -> bool:
        """Also busy while the From Internet screen is open."""
        return super().busy_for_shared() or self.internet_url is not None

    def open_internet(self, url: str = "", name: str = "") -> None:
        """Show the From Internet screen."""
        self.internet_url = toga.TextInput(
            value=url, placeholder="https://github.com/owner/project", flex=1
        )
        self.internet_name = toga.TextInput(
            value=name, placeholder="Its own name, if left empty", flex=1
        )
        self.internet_button = toga.Button("Preview", on_press=self.find_on_internet)
        self.internet_activity = LabelledActivity(display="none", margin=(4, 0))
        self.push_screen(
            TITLE,
            toga.Column(
                margin=8,
                children=[
                    *self.back_row(self.close_internet, "Cancel"),
                    toga.Label("URL"),
                    toga.Box(children=[self.internet_url]),
                    toga.Label("Name (optional)"),
                    toga.Box(children=[self.internet_name]),
                    toga.Label(
                        # Lines short enough for an iPhone SE in portrait
                        "A public GitHub, GitLab or Bitbucket\n"
                        "project (git+https:// works too), a .py or\n"
                        ".zip file, or a package's name on PyPI.\n"
                        "Running it later checks for a newer version."
                    ),
                    self.internet_button,
                    self.internet_activity,
                ],
            ),
            on_back=self.close_internet,
        )

    @guarded
    def close_internet(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Back, adding nothing; a download still going is ignored."""
        self.internet_url = None
        self.internet_name = None
        self.pop_screen()
        self.next_shared()

    @guarded
    async def find_on_internet(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Preview: download what the URL points at, and show it."""
        field, button = self.internet_url, self.internet_button
        if field is None or button is None or not button.enabled:
            return
        typed_name = str(self.internet_name.value) if self.internet_name else ""
        activity = self.internet_activity
        folder = self.origin_scratch()
        used = False
        button.enabled = False
        try:
            target = origins.parse(str(field.value))
            activity.style.display = "pack"
            activity.update(f"Getting {target.name}")
            release, path = await self.online(self._get, target, Path(folder.name))
            if self.internet_url is not field:
                return  # cancelled meanwhile
            item = self.get_current_dir() / item_name(target, path, typed_name)
            path = path.rename(path.with_name(item.name))
            self.arrival = Arrival(target, release, path, item)
            self._arrival_folder = folder
            used = True
            self.show_arrival(self.arrival)
        except (origins.OriginProblem, OSError) as error:
            if self.internet_url is field:
                await self.info(str(error), TITLE)
        finally:
            button.enabled = True
            activity.update("", on=False)
            activity.style.display = "none"
            if not used:
                folder.cleanup()

    @staticmethod
    def _get(
        client: Any, target: origins.Target, scratch: Path
    ) -> tuple[origin_fetch.Release, Path]:
        release = origin_fetch.newest(client, target, scratch)
        assert release is not None  # no ETag was given
        return release, origin_fetch.fetch(client, target, release, scratch)

    def show_arrival(self, arrival: Arrival) -> None:
        """What was downloaded, as its Info page, with Cancel and Add."""
        path, target = arrival.path, arrival.target
        title, body, usable = self.import_preview(
            "folder" if path.is_dir() else "file", str(path)
        )
        version = origins.short(target.kind, arrival.release.version)
        note = f"From {target.url}, version {version}."
        if arrival.item.exists():
            note += (
                f" It replaces the {arrival.item.name} that is already here, which "
                "is kept as a backup."
            )
        view = toga.WebView(flex=1, on_navigation_starting=self.open_external)
        self.load_page(view, f"{body}\n<p>{escape(note)}</p>")
        top = toga.Row(
            children=[
                toga.Button("✕ Cancel", on_press=self.cancel_arrival),
                toga.Box(flex=1),
                toga.Button("Add", on_press=self.add_arrival, enabled=usable),
            ]
        )
        self.push_screen(
            title, toga.Column(children=[top, view]), on_back=self.cancel_arrival
        )

    def _drop_arrival(self) -> Arrival | None:
        arrival, self.arrival = self.arrival, None
        return arrival

    def _clean_arrival(self) -> None:
        folder, self._arrival_folder = self._arrival_folder, None
        if folder is not None:
            folder.cleanup()

    @guarded
    def cancel_arrival(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Back to the URL, adding nothing."""
        self._drop_arrival()
        self._clean_arrival()
        self.pop_screen()

    @guarded
    async def add_arrival(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Add: put it in Documents, and remember where from."""
        arrival = self._drop_arrival()
        if arrival is None:
            return
        self.pop_screen()  # the preview
        root = self.category_dirs()["Documents"].resolve()
        key = PurePosixPath(arrival.item.resolve().relative_to(root).as_posix())
        store = self.origin_store()
        before = store.origins.get(key.as_posix())
        # The same thing added again is an update: the user's own files stay
        same = before is not None and before.url == arrival.target.url
        try:
            files = await asyncio.to_thread(origins.file_hashes, arrival.path)
            previous = await asyncio.to_thread(
                origins.install,
                arrival.item,
                arrival.path,
                before.files if before is not None and same else None,
            )
            if previous is not None:
                self.prune_backups(arrival.item)
            store.put(
                key,
                origins.Origin(
                    arrival.target.kind,
                    arrival.target.url,
                    arrival.target.name,
                    arrival.release.version,
                    arrival.release.etag,
                    files=files,
                ),
            )
        except (OSError, ValueError) as error:
            await self.error(f"Couldn't add it: {error}", TITLE)
            return
        finally:
            self._clean_arrival()
        self.internet_url = None
        self.internet_name = None
        self.close_new_screens()
        self.reload_menu(self.script_list)
        looks = (
            "" if arrival.target.pinned else " Running it checks for a newer version."
        )
        await self.info(f"Added {arrival.item.name}.{looks}", "Added")
        self.next_shared()

    def close_new_screens(self) -> None:
        """Close From Internet, and the New screen if it is under it."""
        self.pop_screen()
