"""Take over the screen, with Back where the platform puts it.

Like back_button.py, but on iOS Back is a chevron at the left of the navigation
bar, and on Android it is the system Back gesture or button, as in any app.
Only desktops show a Back button in the screen itself.

That Back comes from togax_jkingok.back, if it is installed (MyPyStub bundles
it). The import is optional: without it, the screen shows its own Back button
everywhere, as back_button.py does.

It runs as a standalone app too. There, Android's Back needs
``back.prepare()`` called before the app is made (MyPyStub has already done it).
"""

import sys
from typing import Any

import toga

back: Any = None  # togax_jkingok.back, if it is installed
try:
    from togax_jkingok import back
except ImportError:  # not installed: the screen's own Back button instead
    pass


def take_over(app: toga.App) -> None:
    """Swap in our own screen. Runs on the app's main thread."""
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    # The launcher's stack of screens, if there is one: push its screen, so the
    # run ends when it's popped again. Standalone, keep a stack of our own. It
    # is pushed once our screen is built, so a failed build changes nothing.
    stack: list[tuple[str, Any]] = getattr(window, "content_stack", [])
    platform_back = back is not None and back.system_back()
    remove_handler = None

    def showing() -> bool:
        """Whether our screen is still the one showing."""
        return window.content is screen

    def go_back(widget: Any = None) -> bool:
        # Restoring what was there before hands the screen back
        if not showing():
            return False
        title, content = stack.pop()
        window.title = title
        window.content = content
        if remove_handler is not None:
            remove_handler()  # Back is the app's (or the launcher's) again
            back.update()
        return True

    children: list[toga.Widget] = []
    if not platform_back:
        # No Back from the platform: a button of our own, at the top
        children.append(toga.Row(children=[toga.Button("‹ Back", on_press=go_back)]))
    where = {
        "ios": "the ‹ at the top left",
        "android": "Android's Back gesture or button",
    }.get(sys.platform if platform_back else "", "the ‹ Back button above")
    children.append(
        toga.Label(f"This screen belongs to the prototype.\nGo back with {where}.")
    )
    screen = toga.Column(children=children, margin=10)
    stack.append((window.title, window.content))
    window.title = "Better Back"
    window.content = screen

    if back is not None and platform_back:
        # Ours is asked first while this screen shows (it stacks on any other)
        remove_handler = back.add_handler(app, showing, go_back)
        back.update()


def main() -> None:
    """Ask the app's main thread to show the takeover screen."""
    app = toga.App.app
    if app is None:
        print("No app running?")
        return
    # Scripts run on a background thread; widgets must change on the main thread
    app.loop.call_soon_threadsafe(take_over, app)
    print("Took over the screen; go Back to return.")


if __name__ == "__main__":
    main()
