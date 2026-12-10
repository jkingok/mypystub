"""Toga's iOS MainWindow, with its UIWindow made for the scene (iOS only).

See :mod:`togax_jkingok.scene_window`. Imported only on iOS: it needs
toga_iOS. No Objective-C class is defined or looked up here.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

import toga
import toga.platform
from toga_iOS.libs import (  # pyright: ignore[reportMissingImports]
    UIApplication,
    UIWindow,
    UIWindowScene,
)
from toga_iOS.window import (  # pyright: ignore[reportMissingImports]
    MainWindow,
)

from . import incoming, scene_window

log = scene_window.log


class SceneMainWindow(MainWindow):  # type: ignore[misc, valid-type]
    """Toga's iOS main window, whose UIWindow is made for the app's scene.

    For a Toga without scene hooks (upstream before jkingok/beeware-toga#4).

    Toga makes the window before UIKit has connected a scene, so it starts as
    Toga's own. The first time ``native`` is read once a scene is connected
    (the scene delegate reads it to attach the window), a window is made for
    that scene and Toga's content moves into it.
    """

    _native: Any = None
    _for_scene: bool = False

    @property
    def native(self) -> Any:  # pyright: ignore[reportIncompatibleVariableOverride]
        """The UIWindow: made for the scene, once there is one."""
        if not self._for_scene and self._native is not None:
            scene = connected_scene()
            if scene is not None:
                self._move_to(scene)
        return self._native

    @native.setter
    def native(self, window: Any) -> None:
        self._native = window
        self._for_scene = scene_window.made_for_scene(window)

    def _move_to(self, scene: Any) -> None:
        """Make a window for `scene`, and move Toga's content into it."""
        old = self._native
        new = UIWindow.alloc().initWithWindowScene(scene)
        new.backgroundColor = old.backgroundColor
        root = old.rootViewController
        if root is not None:
            old.rootViewController = None  # a controller has one window
            new.rootViewController = root
        scene_window.remember(new)
        self._native = new
        self._for_scene = True
        # Normally the scene delegate is about to attach and show the window
        # it asked for. If the old one was already showing in the scene,
        # this takes its place there.
        showing = old.windowScene is not None and not old.hidden
        if showing:
            delegate = scene.delegate
            if delegate is not None:
                delegate.window = new
            new.makeKeyAndVisible()
            old.hidden = True
        log.debug(
            "Main window made for its scene%s",
            " (replacing one shown)" if showing else "",
        )


def connected_scene() -> Any:
    """The app's window scene, or None before UIKit has connected one."""
    try:
        scenes = UIApplication.sharedApplication.connectedScenes
        objects: Any = scenes.allObjects  # a property, or its getter
        if callable(objects):
            objects = objects()
        for scene in cast(Iterable[Any], objects):
            if scene.isKindOfClass(UIWindowScene):
                return scene
    except Exception:
        log.debug("No window scene to read", exc_info=True)
    return None


class NotedMainWindow(MainWindow):  # type: ignore[misc, valid-type]
    """Toga's iOS main window, where Toga makes the UIWindow for the scene.

    A Toga with scene hooks (jkingok/beeware-toga#4) replaces the window with
    one made for the scene as the scene connects. This only notes that it
    did, for SafeArea (see scene_window.made_for_scene); if the window stays
    the one made at start-up, it isn't noted and SafeArea warns.
    """

    def uikit_scene_willConnectToSession_options(
        self, delegate: Any, scene: Any, session: Any, options: Any
    ) -> None:
        """Attach the window as Toga does, then note a window made for the scene."""
        startup = self.native
        super().uikit_scene_willConnectToSession_options(
            delegate, scene, session, options
        )
        if self.native is not startup:
            scene_window.remember(self.native)
        # URLs that launched the app (shared from another app, or Open In)
        contexts = None if options is None else getattr(options, "URLContexts", None)
        if contexts is not None:
            receive_url_contexts(contexts)

    def uikit_scene_openURLContexts(self, scene: Any, URLContexts: Any) -> None:
        """Hand URLs sent to the running app to :mod:`togax_jkingok.incoming`."""
        super().uikit_scene_openURLContexts(scene, URLContexts)
        receive_url_contexts(URLContexts)


def all_objects(collection: Any) -> list[Any]:
    """The members of an NSSet (or NSArray), whose allObjects may be a property."""
    objects: Any = collection.allObjects
    if callable(objects):
        objects = objects()
    return list(cast(Iterable[Any], objects))


def received_folder() -> Path:
    """Where items sent to the app are copied: a folder in the app's cache."""
    app = toga.App.app
    assert app is not None, "the app exists before its scene connects"
    return Path(app.paths.cache) / "received"


def receive_url_contexts(contexts: Any) -> None:
    """Give what each UIOpenURLContext in `contexts` sends to incoming.receive.

    A file outside the app (opened in place) can be read only while its
    security-scoped access is held, so it is copied before that is given up.
    """
    for context in all_objects(contexts):
        url = context.URL
        if url is None:
            continue
        scoped = bool(url.isFileURL) and bool(
            url.startAccessingSecurityScopedResource()
        )
        try:
            item = incoming.item_for_url(str(url.absoluteString), received_folder())
        except OSError:
            log.warning("Couldn't read what was sent: %s", url, exc_info=True)
            continue
        finally:
            if scoped:
                url.stopAccessingSecurityScopedResource()
        if item is None:
            log.info("Ignored a URL sent to the app: %s", url)
        else:
            incoming.receive(item)


def implementation() -> type:
    """The MainWindow to register: Toga's own swap where it has one, else ours."""
    if hasattr(MainWindow, "uikit_scene_willConnectToSession_options"):
        return NotedMainWindow
    return SceneMainWindow


def register() -> bool:
    """Register a MainWindow based on :func:`implementation`, if it can be.

    Not once Toga has loaded a MainWindow, which would only affect windows
    made after it with a warning, or something else has registered one.
    """
    if "MainWindow" in vars(toga.platform.get_factory()):
        log.debug("Main window not made for its scene: Toga's is already in use")
        return False

    @toga.register_impl("MainWindow")
    class AppMainWindow(implementation()):  # type: ignore[misc, valid-type]
        """The app's iOS main window: see :func:`implementation`."""

    return True
