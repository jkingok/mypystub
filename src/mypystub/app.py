"""
Application initialization and log redirection.

Manages application startup (`MyApp`) and redirects standard output/error to
disk (see :mod:`logfile`).
"""

import asyncio
import logging
import os
import sys
import threading
import traceback
from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Any, cast

import toga
from togax_jkingok import back, incoming

from . import datafolder, hooks, inbox, logfile, run_handlers, skills_folder, ui

log = logging.getLogger(__name__)


class MyApp(toga.App):
    """
    Main Toga Application instance
    """

    def __init__(self, user_documents_dir: Path | None = None, **kwargs: Any):
        """
        Initializes the Toga application instance.

        :param user_documents_dir: Optional path to user Documents folder for log redirection.
        :type user_documents_dir: Path | None
        :param kwargs: Additional keyword arguments for Toga App initialization.
        """
        super().__init__(**kwargs)
        self._documents_override = user_documents_dir

    def prepare_folders(self) -> None:
        """Make the data folder, and start the log (#351).

        The List's folder is the app's data folder on every platform. The
        ``Documents`` link earlier versions put in it is removed (see
        :mod:`datafolder`); the log lives in the app's logs folder. This runs in :meth:`startup`, not in ``__init__``: on
        Android, Toga's paths ask the Activity, which doesn't exist until
        startup. The few lines logged before this point are discarded.
        """
        data = Path(self.paths.data)
        data.mkdir(parents=True, exist_ok=True)
        datafolder.remove_link(data)
        # Android's old README was beside the data folder, in the files folder
        datafolder.ensure_readme(
            data, data.parent if sys.platform == "android" else None
        )
        self.user_documents_dir = self._documents_override or data
        inbox.hide_in(data, sys.platform)
        try:
            skills_folder.refresh(data, sys.platform)  # #383
        except OSError as error:
            log.warning(f"Couldn't update the Skills folder: {error}")
        logs = Path(self.paths.logs)
        logs.mkdir(parents=True, exist_ok=True)
        if logfile.current() is None:  # startup runs again for a new Activity
            logfile.install(logs / "app_runtime.log")

    @staticmethod
    def startup_into(app: toga.App, fresh: bool = False) -> None:
        """
        Constructs and presents the application main window and prototype layout.

        :param app: Toga application instance.
        :type app: toga.App
        :param fresh: True for the launch's first build, into the empty window
            (a window is made only if there isn't one).
        :type fresh: bool
        """
        if app.main_window is None:
            app.main_window = toga.MainWindow(title=app.formal_name)
        mw = app.main_window
        assert isinstance(mw, toga.MainWindow)

        def global_generic_exception_handler(
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            exc_traceback: TracebackType | None,
            exc_message: str | None = None,
        ) -> None:
            """
            Generic handler of uncaught exceptions into a Toga dialog via a threadsafe task.
            """
            if exc_value is not None:
                hooks.report_exception(
                    exc_type or type(exc_value), exc_value, exc_traceback
                )
            app.loop.call_soon_threadsafe(
                cast(
                    Callable[[], None],
                    lambda mw=mw: asyncio.create_task(
                        mw.dialog(
                            toga.ErrorDialog(
                                "Error Occurred",
                                exc_message if exc_message else str(exc_value),
                            )
                        )
                    ),
                )
            )

        def global_async_exception_handler(
            _loop: asyncio.AbstractEventLoop, context: dict[str, Any]
        ) -> None:
            """
            Trigger for uncaught exceptions via the asyncio event loop.
            """
            exc = context.get("exception")
            global_generic_exception_handler(
                None,
                exc,
                exc.__traceback__ if exc is not None else None,
                None if exc is not None else context.get("message"),
            )

        def global_sync_exception_handler(
            exc_type: type[BaseException],
            exc_value: BaseException,
            exc_traceback: TracebackType | None,
        ) -> None:
            """
            Trigger for normal uncaught exceptions.
            """
            global_generic_exception_handler(exc_type, exc_value, exc_traceback)

        def global_thread_exception_handler(args: threading.ExceptHookArgs) -> None:
            """
            Trigger for threaded uncaught exceptions.
            """
            global_generic_exception_handler(
                args.exc_type, args.exc_value, args.exc_traceback
            )

        def global_unraisable_handler(unraisable: Any) -> None:
            """
            Trigger for exceptions Python can't raise, such as one in a callback
            Rubicon's run loop calls through ctypes (loop.call_soon).
            """
            global_generic_exception_handler(
                unraisable.exc_type, unraisable.exc_value, unraisable.exc_traceback
            )

        # Set up standard Python thread hooks
        sys.excepthook = global_sync_exception_handler
        threading.excepthook = global_thread_exception_handler
        sys.unraisablehook = global_unraisable_handler

        # Attach custom handler to Toga's asyncio loop
        loop = asyncio.get_event_loop()
        loop.set_exception_handler(global_async_exception_handler)

        try:

            def on_done(_: Any) -> None:
                # Done may be called from any thread; change the window on the loop
                app.loop.call_soon_threadsafe(MyApp.unstack_from, app)

            p = ui.Prototype(host_app=app, on_done=on_done)
            cast(Any, app).proto = p

            t = p.title or app.formal_name
            if mw.content and not fresh:  # fresh: the window is still empty
                if not hasattr(mw, "content_stack"):
                    cast(Any, mw).content_stack = []
                getattr(mw, "content_stack", []).append((mw.title, mw.content))
            mw.title = t
            mw.content = p.get_content()
            if fresh:
                p.apply_log_policy()  # Preserve Logs off: start with an empty log
            tab = p.choose_start_tab()
            # Something shared to the app launched it: resume the place it
            # lands in, but ask nothing (no rerun, no Quick Start) over it
            shared = incoming.has_pending()
            if fresh:
                # Resume where the user was, or offer the Quick Start, once the
                # window is up (startup shows it in its finally), so a dialog
                # has a window to open over. A start that chose the Help tab
                # itself (a new user, or a new version) doesn't resume.
                app.loop.call_soon(
                    lambda: app.loop.create_task(
                        p.start_session(allow_resume=tab == "List", ask=not shared)
                    )
                )
            if fresh:  # backup versions that got too old since the last launch
                app.loop.call_soon(lambda: app.loop.create_task(p.prune_all_backups()))
            # Previews what's shared to the app (and anything already waiting)
            app.loop.call_soon(p.listen_for_shared)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            app.loop.create_task(mw.dialog(toga.ErrorDialog("Error Occurred", str(e))))
        finally:
            if not mw.visible:
                mw.show()

    @staticmethod
    def unstack_from(app: toga.App) -> None:
        """
        Pops and restores the previous window view layout from the content stack.

        :param app: Toga application instance.
        :type app: toga.App
        """
        if (
            hasattr(mw := app.main_window, "content_stack")
            and len(cs := getattr(mw, "content_stack", [])) > 0
        ):
            t, c = cs.pop()
            assert isinstance(mw, toga.MainWindow)
            mw.title = t
            mw.content = c

    def startup(self) -> None:
        """Show an empty window, then build the launcher in it (:meth:`finish_startup`).

        Only what can't fail runs here; Toga calls it, and an error from it
        would end the app before anything is on screen.
        """
        window = toga.MainWindow(title=self.formal_name)
        # An empty window, as the launcher's will look, so nothing jumps
        window.content = toga.Box()
        self.main_window = window
        window.show()
        # The rest can fail: it runs once the window is up, and a failure is
        # shown in it instead of ending the app with nothing on screen
        self.loop.call_soon(self.finish_startup)

    def finish_startup(self) -> None:
        """Make the folders and build the launcher in the empty window."""
        try:
            self.prepare_folders()
            MyApp.startup_into(self, True)
        except Exception:  # noqa: BLE001  (shown, not raised: there's no one to catch it)
            report = traceback.format_exc()
            # Logging reaches stderr (logcat, the console) if the log isn't set up
            log.error(f"MyPyStub couldn't start:\n{report}")
            cast(toga.Window, self.main_window).content = startup_failure(report)


def startup_failure(report: str) -> toga.Widget:
    """What the window shows when the launcher couldn't be built: the traceback."""
    return toga.Column(
        flex=1,
        children=[
            toga.Label("MyPyStub couldn't start.", margin=8),
            toga.MultilineTextInput(value=report, readonly=True, flex=1),
        ],
    )


def export_ssl_cert_bundle() -> None:
    """
    Points ``SSL_CERT_FILE`` at certifi's CA bundle before any network client is created.

    On iOS, httpx2 (via truststore) finds no usable system CA store, so TLS
    verification fails for scripts that declare dependencies in their header.
    httpx2 checks ``SSL_CERT_FILE`` before falling back to truststore.
    An existing ``SSL_CERT_FILE`` is left untouched.
    """
    try:
        import certifi
    except ImportError as e:
        log.warning(f"certifi unavailable, SSL_CERT_FILE not exported: {e}")
        return
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def bootstrap_application() -> Any:
    """
    Bootstraps the application environment on device launch.

    Exports `SSL_CERT_FILE` for certifi's CA bundle and returns a
    :class:`MyApp` instance; its startup makes the folders and the log.

    :returns: The application instance.
    :rtype: toga.App
    """

    export_ssl_cert_bundle()
    # Android: before the app, so Toga makes its App ours
    back.prepare()
    incoming.prepare()
    return MyApp()


def activity_was_recreated(app: toga.App) -> bool:
    """Whether this is Android's new Activity in a process that outlived the last.

    Android can destroy the Activity (Back at the root on Android 15 and later,
    or the system reclaiming it) while the process, the Python interpreter and
    the Toga app stay alive. Briefcase then runs this module again for the new
    Activity, which has no UI: the Toga app still belongs to the old one. Always
    False off Android.
    """
    if sys.platform != "android":
        return False
    from java import jclass  # type: ignore[import-not-found]  # Chaquopy

    listener = getattr(getattr(app, "_impl", None), "_listener", None)
    current = jclass("org.beeware.android.MainActivity").singletonThis
    return listener is not None and listener.native != current


def main() -> toga.App | None:
    """
    Application entry point called by Briefcase or __main__.py.

    :returns: Application instance or None if added to existing event loop.
    :rtype: toga.App | None
    """
    if not (a := toga.App.app):
        return bootstrap_application()
    elif activity_was_recreated(a):
        # Build the UI again, for the new Activity, as a first launch does
        log.warning("Android recreated the Activity: building the UI again")
        # The folders and log are checked again, as on a first start: both are
        # idempotent, so an existing link and log are kept as they are (#358)
        cast(MyApp, a).prepare_folders()
        for old in list(a.windows):  # Android allows only one window; the old
            a.windows.discard(old)  # one belongs to the Activity that was destroyed
        # Startup has run once: a window made now would build menus through a
        # window method Android doesn't have. Startup sets the hook again.
        a.commands.on_change = None
        # A share may be what started this Activity: keep it for the new UI,
        # which listens once it's built, not the old one
        run_handlers.launcher_rebuilt()
        a._impl.create()  # pyright: ignore[reportAttributeAccessIssue]
    elif a.loop:
        a.loop.call_soon(cast(Callable[[], None], lambda a=a: MyApp.startup_into(a)))
    else:
        MyApp.startup_into(a)
    return None
