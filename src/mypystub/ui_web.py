"""Showing a web app over the launcher, with its console in the Script tab (#372).

A single ``.html`` page is given to the WebView as it is (``set_content``),
with the console shim (web_console) as its first script. A folder with an
``index.html`` is served from 127.0.0.1, since its page loads the files beside
it; the shim is added once a page has loaded. While the app is showing, its
console messages are copied to the Script tab now and then: output to the
output pane, warnings and errors to the error pane, or with the Experimental
Console on, all into the console, errors in red. If there were errors, Back
shows the Script tab.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

import toga

from . import web_console, webapps
from .errors import guarded
from .ui_output import OutputMixin

log = logging.getLogger(__name__)

# How often the page's console is read, in seconds
POLL = 0.5
# A single page's own address (iOS): an https origin, so WebKit reports its
# errors in full rather than as "Script error." (an about:blank page's are
# hidden). The .invalid domain is reserved, so it can never be a real site.
PAGE_ROOT = "https://mypystub.invalid/"


class WebMixin(OutputMixin):
    """Opens web app rows over the launcher."""

    def open_web_app(self, row: Any) -> None:
        """Show a web app over the launcher; Back closes it.

        Links to other sites open in the browser; only the app's own pages
        load in the view.
        """
        root, page = Path(row.web_root), str(row.web_page)
        server: webapps.StaticServer | None = None
        html: str | None = None
        served = ""
        try:
            if Path(row.project_dir).is_file():  # a single page, not a folder
                html = (root / page).read_text(encoding="utf-8", errors="replace")
            else:
                server = webapps.StaticServer(root, page)
                served = server.start()
        except OSError as error:
            asyncio.create_task(
                self.error(f"Couldn't open the web app: {error}", "Web")
            )
            return

        @guarded
        def navigate(widget: toga.WebView, url: str, **kwargs: Any) -> bool:
            if server is not None and url.startswith("http://127.0.0.1:"):
                return True
            if url.startswith(PAGE_ROOT):
                return False  # a link within the page has nowhere else to go
            if url.startswith(("http://", "https://", "mailto:")):
                return self.open_external(widget, url=url)
            # Anything else (about:, data:, javascript:) stays put: Toga can
            # only load http(s) URLs once a handler allows one
            return False

        # A page is given as content when the view is made: setting it later
        # follows the view's own first load of about:blank, and iOS lets only
        # the one load it was given through without asking navigate
        view = toga.WebView(
            url=PAGE_ROOT if html is not None else served,
            content=None if html is None else web_console.with_console(html),
            flex=1,
            on_navigation_starting=navigate,
        )
        console = _Console(self, view, inline=html is not None)

        def back(widget: toga.Widget | None = None, **kwargs: Any) -> None:
            console.stop()
            if server is not None:
                server.stop()
            self.pop_screen()
            if console.errors and self.tabs.window is not None:
                self.tabs.current_tab = "Script"

        self.push_screen(
            str(row.title),
            toga.Column(children=[*self.back_row(guarded(back)), view]),
            on_back=back,
        )
        console.start(str(row.title))


class _Console:
    """Copies a web view's console to the Script tab while it is showing."""

    def __init__(self, owner: OutputMixin, view: toga.WebView, inline: bool) -> None:
        self.owner = owner
        self.view = view
        self.inline = inline  # the shim is in the page itself
        self.errors = False
        self.to_tab = False  # only when no script is using the Script tab
        self.console: Any = None  # the Experimental Console, if it's showing
        self._task: asyncio.Task[None] | None = None
        self._stopped = False
        self.title = ""

    def start(self, title: str) -> None:
        """Start reading, and give the Script tab to this app unless a run has it."""
        self.title = title
        # A run started from the launcher has the tab (see RunMixin.running)
        self.to_tab = not getattr(self.owner, "running", False)
        if self.to_tab:
            # As a run does: the Experimental Console or the usual panes, emptied
            self.owner.choose_output()
            self.owner.error_text.value = ""
            self.owner.hide_errors()
            if self.owner.experimental_console:
                self.console = self.owner.console_widget
        try:
            self._task = asyncio.get_running_loop().create_task(self._poll(title))
        except RuntimeError:
            log.debug("No event loop: the web app's console isn't read")

    def stop(self) -> None:
        """Stop reading; what was read stays in the Script tab."""
        self._stopped = True
        if self._task is not None:
            self._task.cancel()
        if self.to_tab:
            self.owner.offer_output(self.title)

    async def _poll(self, title: str) -> None:
        while not self._stopped:
            await asyncio.sleep(POLL)
            try:
                result = await self.view.evaluate_javascript(web_console.DRAIN)
            except Exception as error:  # noqa: BLE001  (the page may be gone)
                log.debug(f"Couldn't read {title}'s console: {error}")
                continue
            messages = web_console.parse(result)
            if messages is None:
                # A served page has loaded (or moved on) without the shim yet
                if not self.inline:
                    try:
                        await self.view.evaluate_javascript(web_console.SHIM)
                    except Exception as error:  # noqa: BLE001  (as above)
                        log.debug(f"Couldn't add {title}'s console: {error}")
                continue
            for message in messages:
                self.show(title, message)

    def show(self, title: str, message: web_console.Message) -> None:
        """Log one message, and put it in the Script tab."""
        if message.is_error:
            self.errors = True
            log.warning(f"{title} (JavaScript {message.level}): {message.text}")
        else:
            log.info(f"{title} (JavaScript): {message.text}")
        if not self.to_tab:
            return
        if self.console is not None:
            # Errors in red in the same view, as a run's stderr is
            stream = "stderr" if message.is_error else "stdout"
            self.console.write(message.line(), stream=stream)
        elif message.is_error:
            self.owner.show_error_output(message.line())
        else:
            self.owner.print_text.value += message.line()
            self.owner.toggle_print(True)
