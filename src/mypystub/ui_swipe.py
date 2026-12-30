"""The list's swipe actions: Info, Setup, and the README and Info screens."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import toga

from . import (
    info_pages,
    row_info,
    scan,
    share_items,
    workdirs,
)
from .errors import guarded
from .pages import html_page, readme_html, without_title
from .run_backups import BackupsSection
from .run_origin import OriginSection
from .run_settings import Layer, RunSettings, quick_start_name
from .run_with import RunWithForm
from .ui_helpers import open_share_sheet
from .ui_updates import UpdatesMixin
from .ui_workdir import WorkdirPickerMixin


class SwipeMixin(WorkdirPickerMixin, UpdatesMixin):
    """Swipe left for Info, swipe right for Setup."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        # The README and Info screens, and the Setup form that's open
        self.readme_page = ""
        self.readme_view: toga.WebView | None = None
        self.run_with_form: RunWithForm | None = None
        self.script_list.on_primary_action = self.handle_info
        self.script_list.on_secondary_action = self.handle_run_with

    @guarded
    def handle_info(self, widget: toga.DetailedList, row: Any, **kwargs: Any) -> None:
        """Swipe left: Info."""
        asyncio.ensure_future(self.show_info(row))

    async def show_info_for(self, path: Path) -> None:
        """Show the Info page of the list row for `path` (a new item, #146)."""
        for row in self.script_list.data:
            if self.row_path(row) == path:
                await self.show_info(row)
                return

    @guarded
    async def show_info(self, row: Any) -> None:
        """Show what's known about a row, or say why there's nothing."""
        kind = row_info.row_type(row)
        title = str(getattr(row, "title", ""))
        if kind == "up":
            await self.info(row_info.up_info_message(self.up_destination(row)), title)
            return
        if kind == "readme":
            self.show_readme(title, Path(row.readme))
            return
        if kind in ("category", "folder"):
            folder = self.row_path(row)
            assert folder is not None
            if readme := row_info.find_readme(folder):
                self.show_readme(title, readme)
                return
            message = row_info.no_readme_message(
                kind, title, scan.folder_summary(folder)
            )
            await self.info(message, title)
            return
        self.show_page(title, self.info_body(row))

    def info_body(self, row: Any) -> str:
        """The Info page for a script, project, package or entry point (#99)."""
        title = str(getattr(row, "title", ""))
        if row_info.row_type(row) == "web":
            return info_pages.web_info_html(
                Path(row.web_root), str(row.web_page), title
            )
        if row_info.row_type(row) == "script":
            return info_pages.script_info_html(Path(row.entry_point), title)
        entry = getattr(row, "entry", None)
        is_entry = row_info.row_type(row) == "entry"
        if Path(row.project_dir).is_file():  # a zipapp is a file, not a folder
            return info_pages.zipapp_info_html(
                Path(row.project_dir), title, entry=entry, show_entries=not is_entry
            )
        return info_pages.project_info_html(
            Path(row.project_dir),
            title,
            entry=entry,
            show_entries=not is_entry,
        )

    def show_readme(self, title: str, readme: Path) -> None:
        """Show a README on its own screen, rendered like the Help page."""
        try:
            text = readme.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            text = f"Couldn't read {readme.name}: {e}"
        self.show_page(title, readme_html(text, readme.name))

    def show_page(self, title: str, body: str) -> None:
        """Show an HTML fragment on its own screen with a Back button.

        Links to the web open in the system browser (see open_external).
        """
        view = toga.WebView(flex=1, on_navigation_starting=self.open_external)
        self.readme_page = html_page(without_title(body, title), self.page_dark_mode())
        view.content = self.readme_page
        self.readme_view = view
        self.push_screen(
            title,
            toga.Column(
                children=[*self.back_row(lambda w=None: self.pop_screen()), view]
            ),
        )

    @guarded
    def handle_run_with(
        self, widget: toga.DetailedList, row: Any, **kwargs: Any
    ) -> None:
        """Swipe right: Setup."""
        asyncio.ensure_future(self.run_with(row))

    @guarded
    async def run_with(self, row: Any) -> None:
        """Open the Setup form, or say why a row has none."""
        kind = row_info.row_type(row)
        title = str(getattr(row, "title", ""))
        if kind == "category":
            self.open_category_setup(str(row.category))
            return
        if kind == "folder":
            self.open_folder_setup(row)  # as a category: what it's inherited (#348)
            return
        if not row_info.runnable(kind) and kind != "package":
            message = row_info.run_with_message(kind, title, self.up_destination(row))
            await self.info(message, title)
            return
        self.open_run_with(row)

    def open_category_setup(self, category: str) -> RunWithForm:
        """Setup for a whole category: what everything in it inherits (#308).

        Environment variables and the working folder; Examples' folder is the
        cache unless changed here.
        """
        return self.container_setup(
            category,
            self.category_key(category),
            inherited=[self.system_layer(), self.setup_layer()],
            note=f"Everything in {category} inherits these.",
            inherited_workdir=(workdirs.default_for(category), "the default"),
        )

    def open_folder_setup(self, row: Any) -> RunWithForm:
        """Setup for a folder: what everything in it inherits (#348).

        The same page as a category's, inheriting from the category, its parent
        folders and Setup, and the working folder the same way.
        """
        title = str(getattr(row, "title", ""))
        return self.container_setup(
            title,
            self.row_key(row),
            inherited=self.inherited_layers(row),
            note=f"Everything in {title} inherits these.",
            inherited_workdir=self.inherited_workdir(row),
            origin=self.origin_section(row),
        )

    def container_setup(
        self,
        title: str,
        key: str,
        *,
        inherited: list[Layer],
        note: str,
        inherited_workdir: tuple[str, str],
        origin: OriginSection | None = None,
    ) -> RunWithForm:
        """The Setup page for a category or folder: variables and working folder.

        Both kinds share it, so they can't drift apart (#348). Inherited rows
        carry the inherited icon, as in the other Setup pages (#349).
        """
        saved = self.settings.get_run_with(key)

        def save(settings: RunSettings) -> None:
            self.settings.set_run_with(key, settings, with_args=False)

        form = RunWithForm(
            title,
            args=None,
            env=saved.env,
            inherited=inherited,
            screens=self,
            on_save=save,
            ask=self.ask,
            tell=self.tell,
            ask_fields=self.ask_fields,
            args_note=note,
            show_inherited=self.show_inherited_env,
            on_show_inherited=self.set_show_inherited_env,
            inherited_icon=self.inherited_icon,
            workdir=saved.workdir,
            inherited_workdir=inherited_workdir,
            origin=None if origin is None else origin.section,
            pick_workdir=self.pick_workdir,
        )
        form.open()
        self.run_with_form = form
        return form

    async def make_quick_start(self, key: str, title: str) -> bool:
        """Offer `key` at launch; confirm first if another is already set.

        Returns whether `key` is now the Quick Start.
        """
        current = self.settings.get_quick_start()
        if current == key:
            return True
        if current and not await self.ask(
            "Quick Start",
            f"{quick_start_name(current)} is the current Quick Start. "
            f"Replace it with {title}?",
        ):
            return False
        self.settings.set_quick_start(key)
        await self.info(f"{title} will be offered when the app opens.", "Quick Start")
        return True

    @guarded
    async def share_row(self, row: Any) -> None:
        """Share a script or zipapp as it is, or a project as a zip (#147)."""
        source = self.row_path(row)
        if source is None:
            await self.info("There is nothing here to share.", "Share")
            return
        try:
            shared = await asyncio.to_thread(
                share_items.prepare_share, source, Path(self.app.paths.cache)
            )
        except OSError as error:
            await self.error(f"Couldn't prepare {source.name} to share: {error}")
            return
        open_share_sheet(self.script_list, shared)

    def open_run_with(self, row: Any) -> RunWithForm:
        """Open the Setup form for a runnable row or a package.

        A package with several entry points has no arguments of its own and
        can't run, so its form sets only the variables its entry points inherit.
        A runnable row can also be made the Quick Start from here.
        """
        key = self.row_key(row)
        title = str(getattr(row, "title", ""))
        saved = self.settings.get_run_with(key)
        runs = row_info.runnable(row_info.row_type(row))

        def save(settings: RunSettings) -> None:
            self.settings.set_run_with(key, settings, with_args=runs)

        def start_share() -> None:
            asyncio.ensure_future(self.share_row(row))

        origin = self.origin_section(row)
        backups = None
        if row_info.row_type(row) in ("script", "project", "zipapp"):
            item = self.row_path(row)
            if item is not None:
                backups = BackupsSection(
                    item,
                    ask=self.ask,
                    tell=self.tell,
                    on_change=lambda: self.reload_menu(self.script_list),
                    prune=self.prune_backups,
                ).content

        form = RunWithForm(
            title,
            args=saved.args if runs else None,
            env=saved.env,
            inherited=self.inherited_layers(row),
            screens=self,
            on_save=save,
            ask=self.ask,
            tell=self.tell,
            ask_fields=self.ask_fields,
            on_quick_start=(
                (lambda: self.make_quick_start(key, title)) if runs else None
            ),
            is_quick_start=runs and self.settings.get_quick_start() == key,
            show_inherited=self.show_inherited_env,
            on_show_inherited=self.set_show_inherited_env,
            inherited_icon=self.inherited_icon,
            on_share=start_share if share_items.share_available() else None,
            backups=backups,
            origin=None if origin is None else origin.section,
            workdir=saved.workdir,
            inherited_workdir=self.inherited_workdir(row),
            pick_workdir=self.pick_workdir,
        )
        form.open()
        self.run_with_form = form
        return form
