"""GUI entry point: take over the window, then hand it back.

Back is the platform's where it has one (the ‹ in the iOS navigation bar, or
Android's Back gesture), from togax_jkingok if it's installed (MyPyStub bundles
it). Otherwise, as on a desktop, the screen has a Back button of its own.
"""

from typing import Any, cast

import toga

back_api: Any = None  # togax_jkingok.back, if it is installed
try:
    from togax_jkingok import back as back_api
except ImportError:  # not installed: a Back button of our own
    pass


def take_over(app: toga.App) -> None:
    """Swap in our own screen, pushing the old one onto the content stack."""
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    stack: list[tuple[str, toga.Widget]] = cast(Any, window).content_stack
    platform_back = back_api is not None and back_api.system_back()
    remove_handler = None

    def back(widget: Any = None) -> bool:
        if window.content is not screen:
            return False
        window.title, window.content = stack.pop()
        if remove_handler is not None:
            remove_handler()  # Back is the launcher's again
            back_api.update()
        return True

    children: list[toga.Widget] = [
        toga.Label("A GUI entry point, sharing the launcher's window.")
    ]
    if not platform_back:
        children.append(toga.Button("Back", on_press=back))
    screen = toga.Box(children=children, direction="column", margin=10)
    stack.append((window.title, window.content))
    window.title = "Two Tools"
    window.content = screen
    if back_api is not None and platform_back:
        remove_handler = back_api.add_handler(
            app, lambda: window.content is screen, back
        )
        back_api.update()


def show() -> None:
    """Ask the app's main thread to show the window."""
    app = toga.App.app
    if app is None:
        print("No app running?")
        return
    app.loop.call_soon_threadsafe(take_over, app)


if __name__ == "__main__":
    show()
