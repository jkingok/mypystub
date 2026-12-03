"""scene_window: the iOS main window is made for its scene (#305, #325).

toga_iOS isn't installed off iOS, so its window and the UIKit classes are
stood in for by small fakes, in place for each test only.
"""

from __future__ import annotations

import importlib
import sys
import types
from collections.abc import Iterator
from typing import Any, ClassVar

import pytest

from togax_jkingok import safe_area, scene_window
from togax_jkingok.safe_area import SafeArea


class Native:
    """A stand-in for a native object: an address and settable attributes."""

    count = 0

    def __init__(self, **attributes: Any) -> None:
        Native.count += 1
        self.ptr = types.SimpleNamespace(value=1000 + Native.count)
        self.__dict__.update(attributes)


class FakeWindow(Native):
    """UIWindow: made with a frame (Toga's way) or for a scene."""

    def __init__(self, scene: Any = None) -> None:
        super().__init__(
            windowScene=scene,
            rootViewController=None,
            backgroundColor="system",
            hidden=True,
            safeAreaInsets=types.SimpleNamespace(top=0, right=62, bottom=21, left=62),
        )

    @classmethod
    def alloc(cls) -> Any:
        return types.SimpleNamespace(
            initWithFrame=lambda frame: cls(),
            initWithWindowScene=lambda scene: cls(scene),
        )

    def makeKeyAndVisible(self) -> None:
        self.hidden = False


class FakeScene(Native):
    def __init__(self) -> None:
        super().__init__(delegate=types.SimpleNamespace(window=None))

    def isKindOfClass(self, cls: Any) -> bool:
        return cls == "UIWindowScene"


class FakeApplication:
    scenes: ClassVar[list[Any]] = []

    class sharedApplication:
        class connectedScenes:
            @staticmethod
            def allObjects() -> list[Any]:
                return FakeApplication.scenes


class TogaMainWindow:
    """toga_iOS's MainWindow, as far as the window's making goes."""

    def __init__(self) -> None:
        self.native = FakeWindow.alloc().initWithFrame(None)
        self.controller = Native()
        self.native.rootViewController = self.controller

    def show(self) -> None:
        self.native.makeKeyAndVisible()


@pytest.fixture
def ios(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """The iOS module, imported against the fakes."""
    libs = types.ModuleType("toga_iOS.libs")
    libs.UIApplication = FakeApplication  # type: ignore[attr-defined]
    libs.UIWindow = FakeWindow  # type: ignore[attr-defined]
    libs.UIWindowScene = "UIWindowScene"  # type: ignore[attr-defined]
    window = types.ModuleType("toga_iOS.window")
    window.MainWindow = TogaMainWindow  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_iOS", types.ModuleType("toga_iOS"))
    monkeypatch.setitem(sys.modules, "toga_iOS.libs", libs)
    monkeypatch.setitem(sys.modules, "toga_iOS.window", window)
    monkeypatch.delitem(sys.modules, "togax_jkingok._ios_scene_window", raising=False)
    monkeypatch.setattr(FakeApplication, "scenes", [])
    module = importlib.import_module("togax_jkingok._ios_scene_window")
    yield module
    sys.modules.pop("togax_jkingok._ios_scene_window", None)


def test_nothing_is_registered_off_ios() -> None:
    assert sys.platform != "ios"
    assert scene_window.use_scene_window() is False


def test_a_window_seen_nowhere_was_not_made_for_its_scene() -> None:
    assert not scene_window.made_for_scene(Native())
    assert not scene_window.made_for_scene(None)


def test_before_a_scene_the_window_is_togas(ios: Any) -> None:
    impl = ios.SceneMainWindow()
    assert not scene_window.made_for_scene(impl.native)
    assert impl.native.rootViewController is impl.controller


def test_the_scene_delegate_gets_a_window_made_for_the_scene(ios: Any) -> None:
    """Read as the scene delegate reads it: content moves to a scene window."""
    impl = ios.SceneMainWindow()
    toga_window = impl.native
    scene = FakeScene()
    FakeApplication.scenes = [scene]

    native = impl.native

    assert native is not toga_window
    assert native.windowScene is scene
    assert scene_window.made_for_scene(native)
    assert native.rootViewController is impl.controller
    assert toga_window.rootViewController is None
    assert native.backgroundColor == "system"
    assert impl.native is native  # made once


def test_a_window_already_showing_is_replaced_in_its_scene(ios: Any) -> None:
    """If Toga's window got the scene first, the new one takes its place."""
    impl = ios.SceneMainWindow()
    toga_window = impl.native
    scene = FakeScene()
    toga_window.windowScene = scene
    toga_window.hidden = False
    FakeApplication.scenes = [scene]

    native = impl.native

    assert scene.delegate.window is native
    assert not native.hidden
    assert toga_window.hidden


def test_a_window_made_after_the_scene_is_made_for_it(ios: Any) -> None:
    scene = FakeScene()
    FakeApplication.scenes = [scene]
    impl = ios.SceneMainWindow()
    assert scene_window.made_for_scene(impl.native)
    assert impl.native.rootViewController is impl.controller


def test_no_scene_if_uikit_refuses(ios: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> list[Any]:
        raise RuntimeError("no")

    monkeypatch.setattr(
        FakeApplication.sharedApplication.connectedScenes, "allObjects", refuse
    )
    assert ios.connected_scene() is None


class FakeFactory:
    def __init__(self, **loaded: Any) -> None:
        self.__dict__.update(loaded)
        self.registered: dict[str, Any] = {}

    def register(self, name: str, impl: type) -> None:
        self.registered[name] = impl
        setattr(self, name, impl)


def test_registered_as_the_main_window(ios: Any) -> None:
    factory = FakeFactory()
    assert ios.register(factory) is True
    assert factory.registered == {"MainWindow": ios.SceneMainWindow}


def test_not_registered_once_toga_has_loaded_its_own(ios: Any) -> None:
    factory = FakeFactory(MainWindow=TogaMainWindow)
    assert ios.register(factory) is False
    assert factory.registered == {}


def test_each_reading_says_whether_the_window_was_made_for_its_scene() -> None:
    """scene_window logs before debug logging can be on, so SafeArea says it too."""
    window = FakeWindow(FakeScene())
    view = types.SimpleNamespace(window=window)
    assert SafeArea._scene_window(view) is False
    scene_window.remember(window)
    assert SafeArea._scene_window(view) is True
    assert SafeArea._scene_window(types.SimpleNamespace(window=None)) is False


def test_a_window_not_made_for_its_scene_is_warned_about_once(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The swap leans on toga_iOS internals; if it stops, say so in the log."""
    monkeypatch.setattr(safe_area, "_warned", False)
    view = types.SimpleNamespace(window=FakeWindow(FakeScene()))
    with caplog.at_level("WARNING", logger=safe_area.log.name):
        SafeArea._scene_window(view)
        SafeArea._scene_window(view)
    assert len([r for r in caplog.records if "wasn't made" in r.message]) == 1


class HookedMainWindow(TogaMainWindow):
    """A toga_iOS with scene hooks, which makes the window for the scene itself."""

    swaps = True

    def uikit_scene_willConnectToSession_options(
        self, delegate: Any, scene: Any, session: Any, options: Any
    ) -> None:
        if self.swaps:
            self.native = FakeWindow.alloc().initWithWindowScene(scene)
        delegate.window = self.native


@pytest.fixture
def hooked(ios: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """The iOS module, imported against a toga_iOS with scene hooks."""
    monkeypatch.setattr(sys.modules["toga_iOS.window"], "MainWindow", HookedMainWindow)
    monkeypatch.delitem(sys.modules, "togax_jkingok._ios_scene_window")
    yield importlib.import_module("togax_jkingok._ios_scene_window")
    sys.modules.pop("togax_jkingok._ios_scene_window", None)


def test_where_toga_makes_the_scene_window_it_is_only_noted(hooked: Any) -> None:
    assert hooked.implementation() is hooked.NotedMainWindow
    impl = hooked.NotedMainWindow()
    scene = FakeScene()
    FakeApplication.scenes = [scene]  # ours would swap on this; Toga's must
    startup = impl.native
    impl.uikit_scene_willConnectToSession_options(scene.delegate, scene, None, None)
    assert impl.native is not startup and impl.native.windowScene is scene
    assert scene_window.made_for_scene(impl.native)


def test_a_hooked_toga_that_keeps_its_window_is_not_noted(
    hooked: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Then SafeArea warns: the window's insets won't turn with the device."""
    monkeypatch.setattr(HookedMainWindow, "swaps", False)
    impl = hooked.NotedMainWindow()
    scene = FakeScene()
    impl.uikit_scene_willConnectToSession_options(scene.delegate, scene, None, None)
    assert not scene_window.made_for_scene(impl.native)


def test_without_hooks_the_swap_is_ours(ios: Any) -> None:
    assert ios.implementation() is ios.SceneMainWindow
