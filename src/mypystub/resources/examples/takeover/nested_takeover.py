"""Take over the screen two levels deep; the run ends back at the launcher.

Back is where the platform puts it, if togax_jkingok is installed (MyPyStub
bundles it): the ‹ in the iOS navigation bar, or Android's Back gesture. Each
level takes Back while it shows. Without it, or on a desktop, each level has a
Back button of its own.
"""

from typing import Any, cast

import toga

back_api: Any = None  # togax_jkingok.back, if it is installed
try:
    from togax_jkingok import back as back_api
except ImportError:  # not installed: Back buttons of our own
    pass


def show_level(app: toga.App, level: int) -> None:
    """Push the current screen and show `level`. Runs on the app's main thread."""
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    # The launcher's stack of screens. Each level pushes the screen it covers and
    # pops it on Back; the run ends when the launcher's own screen is popped.
    # It pushes once its own screen is built, so a failed build changes nothing.
    stack: list[tuple[str, toga.Widget]] = cast(Any, window).content_stack
    platform_back = back_api is not None and back_api.system_back()
    remove_handler = None

    def back(widget: Any = None) -> bool:
        if window.content is not screen:
            return False
        window.title, window.content = stack.pop()
        if remove_handler is not None:
            remove_handler()  # the level below (or the launcher) has Back again
            back_api.update()
        return True

    children: list[toga.Widget] = [toga.Label(f"This is level {level}.")]
    if level < 2:
        children.append(toga.Button("Deeper", on_press=lambda w: show_level(app, 2)))
    if not platform_back:
        children.append(toga.Button("Back", on_press=back))

    screen = toga.Box(children=children, direction="column", margin=10)
    stack.append((window.title, window.content))
    window.title = f"Level {level}"
    window.content = screen
    if back_api is not None and platform_back:
        # Asked before the level below's while this level shows
        remove_handler = back_api.add_handler(
            app, lambda: window.content is screen, back
        )
        back_api.update()


def main() -> None:
    """Ask the app's main thread to show the first level."""
    app = toga.App.app
    if app is None:
        print("No app running?")
        return
    # Scripts run on a background thread; widgets must change on the main thread
    app.loop.call_soon_threadsafe(show_level, app, 1)


if __name__ == "__main__":
    main()
