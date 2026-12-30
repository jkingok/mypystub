"""Paste, and Share to MyPyStub: add a file, folder, archive or text to Documents.

Both end in one preview (:meth:`PasteMixin.preview_item`), given a
:mod:`togax_jkingok.incoming` item. Paste reads it from the pasteboard. Share
to MyPyStub receives it from another app (iOS's Share Sheet or Open In, or
Android's share sheet or Open with, which can send text too): the iOS main
window, or Android's activity, hands it to :mod:`togax_jkingok.incoming`, whose
handler is :meth:`PasteMixin.on_shared`. Either way it goes into the folder of Documents
the list is showing (the one open, or the one Resume put back at launch),
or the top of Documents where nothing writable is showing (the categories,
or a bundled example).
"""

from __future__ import annotations

import asyncio
import sys
import tarfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import toga
from togax_jkingok import clipboard, incoming

from . import archive_preview, info_pages, paste_import, prompts, text_kinds
from .errors import guarded
from .ui_backup_limits import BackupLimitsMixin

SHARED_TITLE = "Shared to MyPyStub"
BUSY_MESSAGE = (
    "{name} was shared to MyPyStub, but something else is open. Finish it, "
    "then share again."
)


def item_kind(item: incoming.Received) -> tuple[str, str]:
    """An item as the preview's ``(kind, value)``: file, folder or text."""
    if isinstance(item, incoming.Folder):
        return ("folder", str(item.path))
    if isinstance(item, clipboard.File):
        return ("file", str(item.path))
    return ("text", item.text)


def item_name(item: incoming.Received) -> str:
    """How a message names the item."""
    return "Some text" if isinstance(item, clipboard.Text) else item.path.name


class PasteMixin(BackupLimitsMixin):
    """Paste a copied file, archive or script into the folder being browsed."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        self.paste_button = toga.Button("Paste", on_press=self.handle_paste)
        self.add_button_icon(self.paste_button, "paste.png")
        if sys.platform not in ("ios", "android"):
            self.paste_button.style.display = "none"  # no pasteboard to read
        # What a shown preview would import, until Cancel or Import
        self._pending_import: tuple[str, str, Path] | None = None
        self._pending_suggestion: str | None = None  # the copied item's own name
        # Pasted text's offered name, fixed when Paste was pressed, so the
        # preview and the name prompt agree however long the preview stays up
        self._pending_stem: str | None = None
        # Whether the item being previewed was shared from another app, not
        # pasted: its dialogs then say "Shared", not "Pasted"
        self._pending_shared = False
        # Shared items: whether one is being dealt with, from its preview until
        # its last dialog closes, and those waiting for their turn
        self._handling_shared = False
        self._shared_waiting: list[incoming.Received] = []
        # What pasted text was taken to be (None: unsure), worked out once per paste
        self._pending_kind: text_kinds.TextKind | None = None
        self._kind_known = False
        self.import_button: toga.Button | None = None

    async def ask_text(self, title: str, label: str, initial: str) -> str | None:
        """Ask for a line of text; None if cancelled."""
        texts = await self.ask_fields(title, "", [prompts.Field(label, initial)])
        return None if texts is None else texts[0]

    @guarded
    async def handle_paste(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Preview what's on the pasteboard, then Cancel or Import it (#36).

        The preview is the Info page of the thing being added, exactly as Info
        will show it afterwards: a script's (pasted text too), a zipapp's, or
        what an archive unpacks to (a project's, or a folder's). Import
        then copies the file, extracts the archive into a new folder, or saves
        the text, asking for a file name only when one is needed (pasted text,
        or a name clash).
        """
        from . import bridge

        if self.category != "Documents":
            await self.info(
                "Open Documents (or a folder in it) first: the bundled examples "
                "can't be changed.",
                "Paste",
            )
            return
        try:
            content = await bridge.read_pasteboard(Path(self.app.paths.cache) / "paste")
        except (OSError, ValueError) as error:
            await self.error(f"Couldn't paste: {error}", "Paste")
            return
        if content is None:
            await self.info(
                "Copy a script as text"
                + (
                    "."
                    if sys.platform == "android"
                    else ", or a file in the Files app, then paste. "
                    "If iOS asks, choose Allow Paste."
                ),
                "Nothing to paste",
            )
            return
        kind, value = content
        if kind == "text":
            self.preview_item(clipboard.Text(value, bridge.suggested_name()))
        else:
            self.preview_item(clipboard.File(Path(value)))

    def listen_for_shared(self) -> None:
        """Receive what's shared to the app from now on (and what's waiting)."""
        incoming.on_receive(self.on_shared)

    def on_shared(self, item: incoming.Received) -> object:
        """incoming's handler: preview `item` once the event loop is free."""
        return asyncio.ensure_future(self.receive_shared(item))

    def busy_for_shared(self) -> bool:
        """Whether a run or a screen (a preview, an editor…) is in the way."""
        return bool(
            getattr(self, "running", False)
            or self.screen_bases
            or self._pending_import is not None
        )

    @guarded
    async def receive_shared(self, item: incoming.Received) -> None:
        """Preview what another app shared, unless something else is open.

        Items shared together, or while another shared one is being previewed,
        take turns, in the order they came.
        """
        if self._handling_shared:
            self._shared_waiting.append(item)
            return
        if self.busy_for_shared():
            await self.info(BUSY_MESSAGE.format(name=item_name(item)), SHARED_TITLE)
            return
        self._handling_shared = True
        try:
            self.preview_item(item, shared=True)
        except BaseException:
            self.next_shared()
            raise

    def next_shared(self) -> None:
        """The shared item being dealt with is done with: preview the next, if any."""
        if not self._handling_shared:
            return
        self._handling_shared = False
        if self._shared_waiting:
            self.on_shared(self._shared_waiting.pop(0))

    def import_title(self, done: bool = False) -> str:
        """The title of the previewed item's dialogs: Paste or Share, or done."""
        if self._pending_shared:
            return "Shared" if done else SHARED_TITLE
        return "Pasted" if done else "Paste"

    def go_to_item_folder(self) -> None:
        """Show the folder an item goes into.

        The folder of Documents being browsed, when there is one (a project
        or zipapp open to its entry points is closed, back to its folder);
        otherwise the top of Documents.
        """
        if self.category == "Documents":
            if self.package_dir is None:
                return
            self.package_dir = None
        else:
            self.show_category("Documents")
        self.reload_menu(self.script_list)

    def preview_item(self, item: incoming.Received, shared: bool = False) -> None:
        """Show the List at `item`'s folder, then its preview: Cancel or Import.

        `shared` is True for an item shared from another app, False for Paste.
        """
        self._pending_shared = shared
        self.go_to_item_folder()
        if self.tabs is not None:
            self.tabs.current_tab = "List"
        kind, value = item_kind(item)
        self._kind_known = False  # pasted text isn't always Python (#333)
        self._pending_suggestion = (
            item.name if isinstance(item, clipboard.Text) else None
        )
        self._pending_stem = (
            paste_import.suggested_stem(self._pending_suggestion, datetime.now())
            if kind == "text"
            else None
        )
        screen_title, body, can_import = self.import_preview(kind, value)
        self._pending_import = (kind, value, self.get_current_dir())
        self.show_import_preview(screen_title, body, can_import)

    def import_preview(self, kind: str, value: str) -> tuple[str, str, bool]:
        """A paste's screen title, Info HTML, and whether it can be imported.

        `kind` is ``"file"``, ``"text"``, or ``"folder"`` (only something shared
        to the app is a folder: a copied one can't be pasted).
        """
        if kind == "folder":
            path = Path(value)
            return path.name, archive_preview.folder_info_html(path, path.name), True
        if kind != "file":
            stem = self.pasted_text_stem()
            detected = self.pasted_text_kind(value)
            if detected is not text_kinds.PYTHON:
                # Not a script, or not sure: say what it looks like (#333)
                ext = (detected or text_kinds.PLAIN).extension
                return (
                    self.import_title(),
                    info_pages.pasted_text_info(
                        detected.label if detected else None, value, f"{stem}{ext}"
                    ),
                    True,
                )
            # The Info page the script will have once it is imported (#189)
            return (
                self.import_title(),
                info_pages.script_info_from_source(value, stem, f"{stem}.py"),
                True,
            )
        path = Path(value)
        name = path.name
        if paste_import.is_archive(name):
            scratch = Path(self.app.paths.cache) / "paste_preview"
            try:
                body = archive_preview.archive_info_html(path, scratch)
            except (OSError, tarfile.TarError, BadZipFile, ValueError):
                body = (
                    f"<h1>{info_pages.escape(name)}</h1>\n"
                    "<p>This archive can't be read, so it can't be imported. It "
                    "may be damaged, or not really an archive.</p>"
                )
                return name, body, False
            return name, body, True
        if paste_import.is_plain_text(name):
            body = (
                f"<h1>{info_pages.escape(name)}</h1>\n"
                "<p>Plain text files can't be imported. If this is a Python script, "
                "rename it to end in .py first, or copy its text and paste that.</p>"
            )
            return name, body, False
        if path.suffix == ".py":
            return name, info_pages.script_info_html(path, path.stem), True
        if path.suffix == ".pyz":
            return name, info_pages.zipapp_info_html(path, path.stem), True
        body = (
            f"<h1>{info_pages.escape(name)}</h1>\n"
            f"<p>{info_pages.escape(name)} will be copied here as it is.</p>"
        )
        return name, body, True

    def show_import_preview(
        self, screen_title: str, body: str, can_import: bool = True
    ) -> None:
        """Show the import preview, with Cancel and Import in place of Back."""
        view = toga.WebView(flex=1, on_navigation_starting=self.open_external)
        self.load_page(view, body)
        self.import_button = toga.Button(
            "Import", on_press=self.confirm_import, enabled=can_import
        )
        top = toga.Row(
            children=[
                toga.Button("✕ Cancel", on_press=self.cancel_import),
                toga.Box(flex=1),
                self.import_button,
            ]
        )
        self.push_screen(
            screen_title, toga.Column(children=[top, view]), on_back=self.cancel_import
        )

    @guarded
    def cancel_import(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Discard the previewed item without importing it."""
        self._pending_import = None
        self.pop_screen()
        self.next_shared()

    @guarded
    def confirm_import(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Import button: carry out the import for the previewed item."""
        asyncio.ensure_future(self._do_import())

    @guarded
    async def _do_import(self) -> None:
        """Perform the pending import, return to the list, then take the next."""
        try:
            await self._import_pending()
        finally:
            self.next_shared()

    async def _import_pending(self) -> None:
        """Import the previewed item, and say what was done."""
        pending = self._pending_import
        self._pending_import = None
        self.pop_screen()
        if pending is None:
            return
        kind, value, folder = pending
        try:
            if kind == "folder":
                added = paste_import.place_folder(Path(value), folder)
            elif kind == "file":
                added = await self.paste_file(Path(value), folder)
            else:
                added = await self.paste_text(value, folder)
        except (OSError, ValueError, tarfile.TarError, BadZipFile) as error:
            verb = "import" if self._pending_shared else "paste"
            await self.error(f"Couldn't {verb}: {error}", self.import_title())
            return
        if added is not None:
            if added.previous is not None:
                self.prune_backups(added.path)
            self.reload_menu(self.script_list)
            await self.info(self.pasted_message(added), self.import_title(done=True))

    @staticmethod
    def pasted_message(added: paste_import.Imported) -> str:
        """What to tell the user about an import: added, replaced, or unchanged.

        Nothing is ever lost to a paste: what it replaces is kept as a
        backup, which the row's Setup lists (#182).
        """
        name = added.path.name
        if added.unchanged:
            return f"{name} is already exactly this, so nothing was changed."
        if added.previous is not None:
            return (
                f"Added {name}. The version it replaced is kept as a backup: "
                "swipe the row right for Setup, then Backup versions."
            )
        return f"Added {name}."

    async def paste_file(
        self, source: Path, folder: Path
    ) -> paste_import.Imported | None:
        """Copy a pasted file, or extract a pasted archive into a folder.

        Whatever is already there is kept as a backup, so nothing asks.
        """
        if paste_import.is_archive(source.name):
            return paste_import.store_archive(source, folder)
        return paste_import.import_file(source, folder)

    def pasted_text_stem(self) -> str:
        """The name offered for pasted text: the one fixed when Paste was pressed.

        Falls back to working it out now if Paste didn't fix one.
        """
        if self._pending_stem is None:
            self._pending_stem = paste_import.suggested_stem(
                self._pending_suggestion, datetime.now()
            )
        return self._pending_stem

    def pasted_text_kind(self, text: str) -> text_kinds.TextKind | None:
        """What pasted `text` is taken to be (None: unsure), worked out once."""
        if not self._kind_known:
            self._pending_kind = text_kinds.detect(text)
            self._kind_known = True
        return self._pending_kind

    async def paste_text(self, text: str, folder: Path) -> paste_import.Imported | None:
        """Save pasted text under a name the user gives, with its kind's extension.

        Python (and what can't be told, which was always taken to be Python
        before) keeps the ``.py`` prompt; a web page is saved as ``.html``,
        Markdown as ``.md`` and so on. When it can't be told, the name the
        user types decides: one ending in ``.py``, ``.html``, ``.md``... is kept,
        and without one it is saved as ``.txt``.
        """
        detected = self.pasted_text_kind(text)
        suggestion = self.pasted_text_stem()
        if detected is None:
            label = "Name it, ending in .py, .html, .md, .json… (else .txt)"
            suggestion = suggestion.removesuffix(".txt")
        elif detected is text_kinds.PYTHON:
            label = "Name for the pasted code (saved as .py)"
        else:
            label = f"Name for the pasted text (saved as {detected.extension})"
            suggestion = suggestion.removesuffix(detected.extension)
        while True:
            typed = await self.ask_text(self.import_title(), label, suggestion)
            if typed is None:
                return None
            if detected is text_kinds.PYTHON:
                name = paste_import.clean_filename(typed)
            elif detected is None:
                name = paste_import.clean_text_name(
                    typed, text_kinds.PLAIN.extension, text_kinds.EXTENSIONS
                )
            else:
                name = paste_import.clean_text_name(typed, detected.extension)
            if name is not None:
                break
            await self.info("Enter a file name.", self.import_title())
        return paste_import.import_text(text, name, folder)
