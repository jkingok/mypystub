"""Android's Back through Toga's back_callback (ui_back and togax back).

Toga's callback starts disabled, and Android has to know before Back is
pressed whether the app will take it, for predictive back. So the launcher
enables it only while :meth:`can_go_back` is true. Skipped where toga_dummy
isn't installed, such as on device.
"""

import sys
import types
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_ui import fresh_stack, run
from togax_jkingok import _android_back, back


class Callback:
    """Toga's back_callback: an AndroidX OnBackPressedCallback."""

    def __init__(self) -> None:
        self.enabled = False  # as Toga makes it

    def setEnabled(self, enabled: bool) -> None:
        self.enabled = enabled


class Dispatcher:
    def __init__(self) -> None:
        self.defaults = 0

    def onBackPressed(self) -> None:
        self.defaults += 1  # the callback stepped aside: Android's own Back


def fake_impl() -> Any:
    dispatcher = Dispatcher()
    native = types.SimpleNamespace(getOnBackPressedDispatcher=lambda: dispatcher)
    return types.SimpleNamespace(
        back_callback=Callback(), native=native, HANDLES_BACK=True
    )


@pytest.fixture
def android(app: toga.App, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The app's implementation, as BackApp on Android would be."""
    monkeypatch.setattr(back, "PLATFORM", "android")
    fake = fake_impl()
    impl = app._impl  # pyright: ignore[reportAttributeAccessIssue]
    for name in ("back_callback", "native", "HANDLES_BACK"):
        monkeypatch.setattr(impl, name, getattr(fake, name), raising=False)
    return impl


@pytest.fixture(autouse=True)
def no_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test starts with no Back handler, as the module keeps one."""
    monkeypatch.setattr(back, "_app", None)
    monkeypatch.setattr(back, "_handlers", [])


def settle(app: toga.App) -> None:
    run(app, __import__("asyncio").sleep(0.01))


def test_disabled_at_the_root_so_android_leaves(
    proto: ui.Prototype, app: toga.App, android: Any
) -> None:
    proto.tab_history[:] = ["List"]
    proto.show_category(None)
    proto.tabs.current_tab = "List"
    android.back_callback.enabled = True
    proto.apply_back()
    assert android.back_callback.enabled is False


def test_enabled_in_a_folder_and_after_another_tab(
    proto: ui.Prototype, app: toga.App, android: Any
) -> None:
    proto.tab_history[:] = ["List"]
    proto.tabs.current_tab = "List"
    proto.subfolder = Path("a")
    assert proto.can_go_back() is True
    proto.show_category(None)
    assert proto.can_go_back() is False
    proto.tabs.current_tab = "Logs"  # not recorded yet: still counts
    assert proto.can_go_back() is True


def test_a_screen_enables_it_and_popping_disables_it(
    proto: ui.Prototype, app: toga.App, android: Any
) -> None:
    """A push or pop of the content stack updates it, once things settle."""
    fresh_stack(proto)
    proto.tab_history[:] = ["List"]
    proto.show_category(None)
    proto.tabs.current_tab = "List"
    proto.push_screen("Info", toga.Box())
    settle(app)
    assert android.back_callback.enabled is True
    proto.pop_screen()
    settle(app)
    assert android.back_callback.enabled is False


def test_a_prototypes_takeover_disables_it(
    proto: ui.Prototype, app: toga.App, android: Any
) -> None:
    fresh_stack(proto)
    stack = proto.content_stack()
    mw = app.main_window
    stack.append((mw.title, mw.content))
    mw.content = toga.Box()
    android.back_callback.enabled = True
    settle(app)
    assert android.back_callback.enabled is False
    mw.title, mw.content = stack.pop()


def test_another_apps_callback_is_left_alone(
    proto: ui.Prototype, app: toga.App, android: Any
) -> None:
    """Run inside another app, the launcher doesn't own its Back."""
    android.HANDLES_BACK = False
    proto.subfolder = Path("a")
    proto.apply_back()
    assert android.back_callback.enabled is False


def test_can_go_back_matches_handle_back(proto: ui.Prototype, app: toga.App) -> None:
    """Asked first, then done: the answer is the same, all the way out."""
    proto.tab_history.clear()
    proto.subfolder = Path("a/b")
    proto.tabs.current_tab = "List"
    proto.refresh_tab(proto.tabs)
    for _ in range(10):
        expected = proto.can_go_back()
        assert proto.handle_back() is expected
        if not expected:
            break
    else:
        pytest.fail("Back never reached the root")


def test_answer_back_runs_the_handler(android: Any) -> None:
    _android_back.answer(android, lambda: True)
    assert android.native.getOnBackPressedDispatcher().defaults == 0


@pytest.mark.parametrize("handler", [None, lambda: False, lambda: 1 / 0])
def test_a_declined_back_falls_through_to_android(android: Any, handler: Any) -> None:
    android.back_callback.enabled = True
    back.add_handler(object(), lambda: True, handler)
    _android_back.answer(android, back.go_back)
    assert android.native.getOnBackPressedDispatcher().defaults == 1
    assert android.back_callback.enabled is False


def test_register_android_back_subclasses_togas_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The class is registered as Toga's App, and sends Back to the handler."""

    class AndroidApp:
        def __init__(self) -> None:
            impl = fake_impl()
            self.back_callback = impl.back_callback
            self.native = impl.native

    package = types.ModuleType("toga_android")
    module = types.ModuleType("toga_android.app")
    module.App = AndroidApp  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_android", package)
    monkeypatch.setitem(sys.modules, "toga_android.app", module)
    registered: dict[str, Any] = {}

    def register_impl(name: str) -> Any:
        return lambda cls: registered.setdefault(name, cls)

    monkeypatch.setattr(toga, "register_impl", register_impl)
    monkeypatch.setattr(back, "PLATFORM", "android")
    assert back.prepare()
    impl = registered["App"]()
    assert isinstance(impl, AndroidApp) and impl.HANDLES_BACK
    calls: list[str] = []
    back.add_handler(object(), lambda: True, lambda: calls.append("back") or True)
    impl.android_handleOnBackPressed()
    assert calls == ["back"]
    assert impl.native.getOnBackPressedDispatcher().defaults == 0
