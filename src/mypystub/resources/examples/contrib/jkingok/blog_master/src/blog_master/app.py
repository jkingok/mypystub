import toga

from . import ui
from .state import state

back = None  # togax_jkingok.back, if it is installed (MyPyStub bundles it)
try:
    from togax_jkingok import back
except ImportError:  # not installed: an Exit button on Setup instead
    pass


def platform_back():
    """Whether Back is the platform's: the iOS bar's ‹, or Android's Back."""
    return back is not None and back.system_back()


class MyApp(toga.App):
    def startup_into(app):
        """Construct and show the Toga application.

        Usually, you would add your application to a main content box.
        We then create a main window (with a name matching the app), and
        show the main window.
        """
        state.proto = ui.Prototype(
            host_app=app, on_done=lambda _: MyApp.unstack_from(app)
        )

        # Update window context and inject the prototype layout
        t = getattr(state.proto, "title", app.formal_name)
        if not app.main_window:
            app.main_window = toga.MainWindow(title=t)
        mw = app.main_window
        # Shown over a host's screen (MyPyStub's), there is somewhere to go
        # back to: the platform's Back where it has one, else Exit on Setup.
        # Decided now, as the host's screen is only pushed once ours is built.
        hosted = bool(mw.content)  # pyright: ignore[reportAttributeAccessIssue]
        state.proto.show_exit = hosted and not platform_back()
        content = state.proto.get_content()
        # Only now that the layout is built, keep the launcher's for Back: a
        # layout that fails to build leaves the launcher as it was
        if hosted:
            if not hasattr(mw, "content_stack"):
                mw.content_stack = []  # pyright: ignore[reportAttributeAccessIssue]
            mw.content_stack.append((mw.title, mw.content))  # pyright: ignore[reportAttributeAccessIssue]
        mw.title = t  # pyright: ignore[reportAttributeAccessIssue]
        mw.content = content  # pyright: ignore[reportAttributeAccessIssue]
        if not mw.visible:  # pyright: ignore[reportAttributeAccessIssue]
            mw.show()  # pyright: ignore[reportAttributeAccessIssue]
        if hosted and platform_back():
            # Back is ours while our layout shows (asked before the host's)
            state.remove_back = back.add_handler(  # pyright: ignore[reportOptionalMemberAccess]
                app,
                lambda: mw.content is content,  # pyright: ignore[reportAttributeAccessIssue]
                state.proto.go_back,
            )
            back.update()  # pyright: ignore[reportOptionalMemberAccess]

    def unstack_from(app):
        if state.remove_back is not None:
            state.remove_back()  # Back is the host's again
            state.remove_back = None
        if (
            hasattr(app.main_window, "content_stack")
            and len(app.main_window.content_stack) > 0  # pyright: ignore[reportAttributeAccessIssue, reportOptionalMemberAccess]
        ):
            t, c = app.main_window.content_stack.pop()  # pyright: ignore[reportAttributeAccessIssue, reportOptionalMemberAccess]
            app.main_window.title = t  # pyright: ignore[reportOptionalMemberAccess]
            app.main_window.content = c  # pyright: ignore[reportAttributeAccessIssue, reportOptionalMemberAccess]
        if back is not None:
            back.update()

    def startup(self):
        return MyApp.startup_into(self)


def main():
    if not (a := toga.App.app):
        return MyApp()
    elif a.loop:
        # Inside MyPyStub: show the layout on the app's loop. The run lasts
        # until Back takes it off the window's content stack.
        a.loop.call_soon(lambda a=a: MyApp.startup_into(a))  # pyright: ignore[reportArgumentType]
    else:
        MyApp.startup_into(a)  # pyright: ignore[reportArgumentType]
    return None


if __name__ == "__main__":
    main()
