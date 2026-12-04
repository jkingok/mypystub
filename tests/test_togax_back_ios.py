"""togax_jkingok.back on iOS: a Back button in the navigation bar.

With a stand-in bar (tests/support_back_ios.py), as there's no UIKit here.
"""

import types
from typing import Any

import pytest

from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from togax_jkingok import _ios_back, back


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> None:
    fresh(monkeypatch)


def test_no_bar_off_ios() -> None:
    assert _ios_back.navigation_item(object()) is None
    assert _ios_back.show(object(), True, lambda: True) is False


def test_found_through_the_root_view_controller() -> None:
    """As navbar.py found it, when there's no container to go through."""
    item = NavigationItem()
    top = types.SimpleNamespace(navigationItem=item)
    native = types.SimpleNamespace(
        rootViewController=types.SimpleNamespace(topViewController=top)
    )
    window = types.SimpleNamespace(_impl=types.SimpleNamespace(native=native))
    assert _ios_back.navigation_item(window) is item


def test_shown_while_back_has_somewhere_to_go(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bar = NavigationItem()
    window = fake_window(bar)
    as_ios(monkeypatch, window)
    depth = [1]

    def go_back() -> bool:
        depth[0] -= 1
        return True

    back.add_handler(
        types.SimpleNamespace(main_window=window), lambda: depth[0] > 0, go_back
    )
    back.update()
    assert bar.leftBarButtonItem is not None
    _ios_back.tapped()
    assert depth == [0]
    assert bar.leftBarButtonItem is None  # go_back updates


def test_off_ios_and_android_nothing_happens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(back, "PLATFORM", "linux")
    back.add_handler(object(), lambda: True, lambda: True)
    back.update()  # no bar to reach, and no error
    assert back.prepare() is False


def test_a_prototypes_own_button_is_left_alone() -> None:
    bar = NavigationItem()
    theirs = object()
    bar.leftBarButtonItem = theirs
    _ios_back.show(fake_window(bar), False, lambda: True, make_item=object)
    assert bar.leftBarButtonItem is theirs


def test_set_once_while_it_stays_shown() -> None:
    bar = NavigationItem()
    for _ in range(3):
        _ios_back.show(fake_window(bar), True, lambda: True, make_item=object)
    assert bar.sets == 1


@pytest.mark.parametrize("handler", [lambda: 1 / 0, lambda: False])
def test_a_failing_or_declining_handler_doesnt_raise(handler: Any) -> None:
    _ios_back.show(fake_window(NavigationItem()), True, handler, make_item=object)
    _ios_back.tapped()  # logged, not raised into Objective-C
    back.add_handler(object(), lambda: 1 / 0, handler)
    assert back.can_go_back() is False
    assert back.go_back() is False
