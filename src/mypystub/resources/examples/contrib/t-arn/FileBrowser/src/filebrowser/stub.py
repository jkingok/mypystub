"""MyPyStub GUI entry point: take over the window, then hand it back."""

from typing import Any, cast

import toga
from toga.style import Pack
from filebrowser import filebrowser
from tatogalib import system
from tatogalib.ui.window import TaGui


class MyPyStubGui():
    def __init__(self, app):
        self.app = app
        self.window = app.main_window
        assert isinstance(self.window, toga.MainWindow)
        self.stack: list[tuple[str, toga.Widget]] = cast(Any, self.window).content_stack
        self.stack.append((self.window.title, self.window.content))
    # __init__

    def show(self):
        if system.get_platform() in ("android", "iOS"):
            self.window.title, self.window.content = self.stack.pop()
    # show
        
# MyPyStubGui


def take_over(app: toga.App) -> None:
    """Swap in our own screen, pushing the old one onto the content stack."""

    def start_app() -> None:
        app = toga.App.app
        stub_gui = MyPyStubGui(app)

        start_folder = str(app.paths.data)
        root_folder = "/"
        if system.get_platform() == "android":
            root_folder = str(app.paths.data.parent.parent)
        if system.get_platform() == "iOS":
            root_folder = start_folder
        fb = filebrowser.FileBrowser(
            app, stub_gui, "Manage files",
            initial_folder=start_folder, root_folder=root_folder, edit_mode=True
        )
        fb.manage_files()
    # start_app

    start_app()
# take_over

def show_soon() -> None:
    """Ask the app's main thread to show the window."""
    app = toga.App.app
    if app is None:
        print("No app running?")
        return
    app.loop.call_soon_threadsafe(take_over, app)
# show_soon

if __name__ == "__main__":
    show_soon()