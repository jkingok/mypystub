"""App Template: your app. Change ``build`` to make it yours.

``main()`` works the same in MyPyStub, in ``briefcase dev`` and as a built app.
It takes over the window. Where something can take the window back (MyPyStub's
launcher keeps a ``content_stack`` on it), there is a Back: the platform's own on
iOS and Android, from togax_jkingok, or a button on the screen elsewhere. As an app
of its own there's nothing to go back to, so there is none.
"""

from typing import Any

import toga

back: Any = None  # Back where the platform puts it, if togax_jkingok is there
try:
    from togax_jkingok import back
except ImportError:  # not installed: a Back button on the screen instead
    pass


def build(app: toga.App) -> None:
    """Make this app's screen. Runs on the app's main thread."""
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    stack: list[Any] | None = getattr(window, "content_stack", None)

    platform_back = back is not None and back.system_back()

    def go_back(widget: Any = None) -> bool:
        if not stack or window.content is not screen:
            return False
        window.title, window.content = stack.pop()
        if platform_back:
            remove_handler()  # Back is the launcher's again
            back.update()
        return True

    count = toga.Label("Pressed 0 times")
    presses = [0]

    def press(widget: toga.Widget) -> None:
        presses[0] += 1
        count.text = f"Pressed {presses[0]} times"
        print(f"Pressed {presses[0]} times")

    children: list[toga.Widget] = [
        toga.Label("Hello from App Template!"),
        toga.Button("Press me", on_press=press),
        count,
    ]
    if stack is not None and not platform_back:
        back_button = toga.Button("‹ Back", on_press=go_back)
        children.insert(0, toga.Row(children=[back_button]))
    screen = toga.Column(margin=8, children=children)
    # Kept for Back once the screen is built, so a failed build changes nothing
    if stack is not None:
        stack.append((window.title, window.content))
    window.title = "App Template"
    window.content = screen
    if stack is not None and back is not None and platform_back:
        # Asked before the launcher's handler while this screen shows
        remove_handler = back.add_handler(
            app, lambda: window.content is screen, go_back
        )
        back.update()


def main() -> None:
    """Show the app. Safe from any thread: the screen is made on the main one."""
    app = toga.App.app
    if app is None:
        print("Start it with `briefcase dev`, or run it in MyPyStub.")
        return
    app.loop.call_soon_threadsafe(build, app)


if __name__ == "__main__":
    main()
