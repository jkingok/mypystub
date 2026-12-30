"""The launcher: Prototype combines the feature mixins and builds the tabs."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import toga
from toga.style import Pack
from togax_jkingok import (
    LabelledSelection,
    SafeColumn,
    clipboard,
    refresh_on_new_width,
    relayout,
    relayout_on_resize,
)

from . import (
    about,
    build_info,
    first_run,
    logfile,
    maintenance,
    resume,
    share_items,
    text_scroll,
)
from .errors import guarded
from .pages import help_html
from .run_settings import quick_start_name
from .ui_actions import ActionsMixin
from .ui_back import BackMixin
from .ui_helpers import (
    create_source_zip,
    narrow_buttons,
    open_share_sheet,
)
from .ui_resume import ResumeMixin
from .ui_run import RunMixin
from .ui_setup import SetupMixin
from .ui_swipe import SwipeMixin

log = logging.getLogger(__name__)

# The Logs tab's buttons: monochrome symbols, like the Setup toolbars, so the
# row looks quiet (Help says what each does). Reload, jump to the newest line,
# copy the log, share it, and clear it
LOG_RELOAD, LOG_BOTTOM, LOG_COPY, LOG_SHARE, LOG_CLEAR = "↻", "⤓", "⧉", "⇪", "⌫"
# What a shared copy of the log is called: a .txt opens anywhere
LOG_SHARE_NAME = "MyPyStub log {stamp}.txt"
# Symbols are small at the default size (as run_with.SYMBOL_SIZE)
SYMBOL_SIZE = 22

# The choices of the Help tab
HELP_PAGES = ("Help", "What's New", "About")


class Prototype(RunMixin, SwipeMixin, ActionsMixin, ResumeMixin, SetupMixin, BackMixin):
    """The launcher's state and screens, built from the feature mixins."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        self.help_selection = LabelledSelection(
            "Show",
            items=list(HELP_PAGES),
            on_change=self.show_help_page,
        )
        # Links (the About page's Source) open in the browser, not in place
        self.help_view = toga.WebView(flex=1, on_navigation_starting=self.open_external)
        self.about_share = toga.Button(
            "Share", on_press=self.handle_about_share, flex=1
        )
        # A backstop to the Source link above: share the actual bundled code
        self.source_share = toga.Button(
            "Share source code", on_press=self.handle_source_share, flex=1
        )
        # Side by side, and out of the layout (not just hidden) away from
        # About, so the other pages get the height they left blank (#389)
        self.help_share_row = toga.Box(
            children=[self.about_share, self.source_share], gap=8, display="none"
        )
        # Scrolls itself, so it isn't put in a ScrollContainer (see print_text)
        self.log_text = toga.MultilineTextInput(
            readonly=True,
            style=Pack(flex=1),
        )

    @guarded
    def reload_logs(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Show the log's current text, scrolled to its newest line (#199)."""
        redirector = logfile.current()
        log_path = redirector.path if redirector else getattr(sys.stdout, "path", None)
        if log_path:
            self.log_text.value = log_path.read_text()
            # The new text isn't laid out yet: scroll once it is
            self.app.loop.call_soon(text_scroll.go_to_bottom, self.log_text)

    @guarded
    def jump_to_log_bottom(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Go to the newest line of the log from wherever it is scrolled to."""
        text_scroll.go_to_bottom(self.log_text)

    @guarded
    async def handle_log_copy(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Copy the whole log as it is now, not just what the tab last loaded."""
        redirector = logfile.current()
        if redirector is None:
            await self.info("There is no log file in this run to copy.", "Copy Log")
            return
        redirector.flush()
        text = redirector.path.read_text(encoding="utf-8", errors="replace")
        if not text:
            await self.info("The log is empty.", "Copy Log")
            return
        try:
            copied = clipboard.write_text(text)
        except Exception as error:  # noqa: BLE001  (Android: too big for it)
            log.warning(f"The log ({len(text)} characters) wasn't copied: {error}")
            copied = False
        if copied:
            await self.info("The log is on the clipboard.", "Copy Log")
        else:
            await self.error(
                f"Couldn't copy the log. Use {LOG_SHARE} to share it as a file.",
                "Copy Log",
            )

    @guarded
    async def handle_log_share(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Share a copy of the log as it is now, as a text file."""
        redirector = logfile.current()
        if redirector is None:
            await self.info("There is no log file in this run to share.", "Share Log")
            return
        copy = share_items.log_copy(
            redirector.path, Path(self.cache_path), LOG_SHARE_NAME
        )
        if not open_share_sheet(widget, copy):
            await self.info("This device has nowhere to share the log.", "Share Log")

    @guarded
    async def handle_clear_now(self, widget: toga.Widget, **kwargs: Any) -> None:
        """Empty the log now, in place and without a restart (#200).

        Always available: it uses the redirector's own truncate(), which does
        not look at the Preserve Logs setting. That switch only decides what
        happens at the next launch.
        """
        redirector = logfile.current()
        if redirector is None:
            await self.info("There is no log file in this run to clear.", "Clear Log")
            return
        size = maintenance.human_size(redirector.size())
        if not await self.confirm(
            f"Delete the log ({size})? This can't be undone.", "Clear Log"
        ):
            return
        freed = redirector.truncate()
        self.log_text.value = ""
        await self.info(
            f"The log is empty now ({maintenance.human_size(freed)} freed).",
            "Log cleared",
        )

    @guarded
    def tab_changed(self, widget: toga.Widget) -> None:
        """A tab was selected: refresh what it shows, once it is showing.

        toga_iOS reports the selection from ``tabBar:didSelectItem:``, before
        the tab bar has switched, so ``current_tab`` is still the tab being
        left. Acting on the next turn of the loop sees the new one everywhere.
        """
        self.app.loop.call_soon(self.refresh_tab, widget)

    @guarded
    def refresh_tab(self, widget: toga.Widget) -> None:
        """Load the current tab's content: the list, the logs or the Help page."""
        if t := widget.current_tab:
            match t.text:
                case "List":
                    self.reload_menu(self.script_list)
                case "Logs":
                    self.reload_logs(widget)
                case "Help":
                    self.show_help_page()
            self.note_tab(str(t.text))
            relayout(getattr(t, "content", None))
        self.apply_window_title()
        self.remember()

    def resume_extras(self) -> dict[str, str | None]:
        """The Setup page open over the tabs, and which Help page is chosen."""
        return {
            "setup_page": self.setup_page,
            "help_page": str(self.help_selection.value),
        }

    async def start_session(self, allow_resume: bool = True, ask: bool = True) -> None:
        """At launch: look as if the app resumed (#188), else offer the Quick Start.

        `allow_resume` is False when the start already chose a tab itself: the
        Help tab for a user who has never run the app, or What's New after an
        update. The saved state is for one version of the app and is ignored
        for any other. If a script was running when the app was ended, ask
        whether to run it again, once, and then skip the Quick Start question.
        `ask` False puts things back but asks neither, as when something shared
        to the app launched it: its preview comes next.
        """
        version = str(self.app.version or "")
        state = None
        if allow_resume and self.resume_enabled:
            state = resume.load(self.resume_path, version)
        asked = False
        if state is not None:
            self.apply_resume(state)
        self.resume_ready = True
        self.remember()  # this launch's state, without the running script
        if not ask:
            return
        if state is not None and state.running:
            asked = await self.offer_rerun(state)
        if not asked:
            await self.offer_quick_start()

    def apply_resume(self, state: resume.Resume) -> None:
        """Put the list, tab and pages back where `state` says they were."""
        dirs = self.category_dirs()
        if state.category in dirs:
            base = dirs[state.category]
            self.show_category(state.category)
            folder = resume.nearest_existing(base, state.folder)
            self.subfolder = Path(folder) if folder else Path()
            if state.package and resume.nearest_existing(base, state.package) == (
                state.package
            ):
                self.package_dir = base / state.package
            self.reload_menu(self.script_list)
        # A Script tab with nothing running is just empty: the list is better
        tab = state.tab if state.tab in ("Logs", "Help", "Setup") else "List"
        if state.help_page in HELP_PAGES:
            self.help_selection.selection.value = state.help_page
        self.tabs.current_tab = tab
        if tab == "Help":
            self.show_help_page()
        elif tab == "Logs":
            self.reload_logs(self.tabs)
        elif tab == "Setup" and state.setup_page in self.SETUP_PAGES:
            self.open_setup_page(str(state.setup_page))

    async def offer_rerun(self, state: resume.Resume) -> bool:
        """Ask whether to run again what was running when the app was ended."""
        row = self.row_for_key(state.running)
        if row is None:
            return False
        name = state.running_title or quick_start_name(state.running or "")
        if not await self.ask(
            "Resume",
            f"The app was closed while {name} was running. Run it again?",
        ):
            return True
        await self.run_row(row)
        return True

    def choose_start_tab(self) -> str:
        """Choose the tab to open on from the version last run (#125, #126).

        - A user who has never run the app opens on Help.
        - The first time a new version is opened, Help shows "What's New".
        - Otherwise, and if the version can't be recorded (every start would
          then look new), the List, as before.

        The running version is recorded for next time. Returns the name of the
        tab that is showing.
        """
        version = self.app.version
        state = first_run.start_state(Path(self.cache_path), version)
        recorded = first_run.record_version(Path(self.cache_path), version)
        # If the version can't be recorded, every start would look like a first
        if recorded and state is first_run.StartState.NEW:
            self.help_selection.selection.value = "Help"
            self.tabs.current_tab = "Help"
        elif recorded and state is first_run.StartState.UPDATED:
            # The first time a new version is opened, show what changed in it
            self.help_selection.selection.value = "What's New"
            self.tabs.current_tab = "Help"
        current: Any = self.tabs.current_tab  # an OptionContainer's tab, or ours
        return str(current.text)

    def about_sections(self, packages: bool = False) -> list[about.Section]:
        """What About shows; `packages` adds them, as the shared report does."""
        paths = {
            "Documents": Path(self.data_path),
            "Data": Path(self.app.paths.data),
            "Cache": Path(self.cache_path),
            "Config": Path(self.app.paths.config),
        }
        return about.collect_environment(
            self.app.formal_name,
            self.app.version,
            paths,
            Path(self.cache_path) / "site_packages",
            aliases=self.configured_aliases(),
            home_page=self.app.home_page,
            packages=packages,
            build=build_info.current(),
        )

    @guarded
    def show_help_page(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        if str(self.help_selection.value) == "About":
            body = about.to_html(self.about_sections())
            # open_share_sheet() is implemented on iOS and Android
            sharing = share_items.share_available()
        elif str(self.help_selection.value) == "What's New":
            changes = self.template_path / "changes.md"
            text = changes.read_text(encoding="utf-8") if changes.exists() else ""
            if any(line.startswith("## ") for line in text.splitlines()):
                body = help_html(text)
            else:
                body = "<h1>What's New</h1>\n<p>Nothing new to report yet.</p>"
            sharing = False
        else:
            help_md = self.template_path / "help.md"
            body = help_html(help_md.read_text()) if help_md.exists() else ""
            sharing = False
        # Both share buttons are shown only on About
        self.help_share_row.style.display = "pack" if sharing else "none"
        self.load_page(self.help_view, body)
        self.remember()

    @guarded
    def handle_about_share(self, widget: toga.Button, **kwargs: Any) -> None:
        try:
            report = Path(self.cache_path) / "about.txt"
            report.write_text(
                about.to_text(self.about_sections(packages=True)), encoding="utf-8"
            )
            open_share_sheet(widget, report)
        except Exception as e:  # noqa: BLE001
            asyncio.create_task(
                self.error(f"Could not share environment details: {e}", "Share")
            )

    @guarded
    def handle_source_share(self, widget: toga.Button, **kwargs: Any) -> None:
        """Share a zip of the app's own Python source, as it runs on device."""
        try:
            archive = create_source_zip(self.app)
            open_share_sheet(widget, archive)
        except Exception as e:  # noqa: BLE001
            asyncio.create_task(
                self.error(f"Could not share the app's source: {e}", "Share source")
            )

    def tab_container(self, *args: Any, **kwargs: Any) -> toga.OptionContainer:
        """The launcher's tabs: Toga's OptionContainer, on iPad as everywhere.

        On iOS a tab first shown at 0 by 0 (as iPadOS 26's floating tab bar
        leaves it) is refreshed, and selected again, once it has a size; see
        togax_jkingok.tabs.
        """
        return toga.OptionContainer(*args, **kwargs)

    def setup_scroll(self) -> toga.ScrollContainer:
        """The Setup tab's menu, which scrolls on small screens."""
        scroll = toga.ScrollContainer(
            horizontal=False,
            flex=1,
            content=toga.Column(margin=(0, 8), children=self.setup_sections()),
        )
        if sys.platform == "ios":
            refresh_on_new_width(
                scroll._impl.document_container, cast(Any, scroll.content).refresh
            )
        return scroll

    def _script_tab(self) -> toga.Widget:
        """The Script tab's content; the launcher keeps hold of the boxes it moves.

        The last row is the activity, or input()'s or getpass()'s question while
        one is asked (see toggle_box). The box is a SafeArea, so that row stays
        above the keyboard.
        """
        return self.script_tab.box

    def get_content(self) -> toga.Widget:
        # return toga.OptionContainer(
        self.tabs = self.tab_container(
            content=[
                (
                    "List",
                    SafeColumn(
                        children=[self.list_actions(), self.script_list],
                    ),
                    self.icon_path / "list.png",
                ),
                (
                    "Script",
                    self._script_tab(),
                    self.icon_path / "eye.png",
                ),
                (
                    "Logs",
                    SafeColumn(
                        children=[
                            self.log_text,
                            narrow_buttons(
                                toga.Row(
                                    children=[
                                        toga.Button(
                                            LOG_RELOAD,
                                            on_press=self.reload_logs,
                                            flex=1,
                                            font_size=SYMBOL_SIZE,
                                        ),
                                        toga.Button(
                                            LOG_BOTTOM,
                                            on_press=self.jump_to_log_bottom,
                                            flex=1,
                                            font_size=SYMBOL_SIZE,
                                        ),
                                        toga.Button(
                                            LOG_COPY,
                                            on_press=self.handle_log_copy,
                                            flex=1,
                                            font_size=SYMBOL_SIZE,
                                        ),
                                        toga.Button(
                                            LOG_SHARE,
                                            on_press=self.handle_log_share,
                                            flex=1,
                                            font_size=SYMBOL_SIZE,
                                        ),
                                        toga.Button(
                                            LOG_CLEAR,
                                            on_press=self.handle_clear_now,
                                            flex=1,
                                            font_size=SYMBOL_SIZE,
                                        ),
                                    ]
                                )
                            ),
                        ],
                    ),
                    self.icon_path / "log-file.png",
                ),
                (
                    "Setup",
                    SafeColumn(children=[self.setup_scroll(), self.setup_tab_activity]),
                    self.icon_path / "settings-sliders.png",
                ),
                (
                    "Help",
                    SafeColumn(
                        children=[
                            self.help_selection,
                            self.help_view,
                            self.help_share_row,
                        ],
                    ),
                    self.icon_path / "interrogation.png",
                ),
            ],
            on_select=self.tab_changed,
        )
        self.show_help_page()
        self.app.loop.call_soon(lambda: self.reload_menu(self.script_list))
        self.content_stack()  # watched from the start, for Back (see ui_back)
        self.update_back()
        relayout_on_resize(self.app.main_window)
        return self.tabs
