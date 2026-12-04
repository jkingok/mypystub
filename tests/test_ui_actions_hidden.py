"""The New and Paste row is hidden where nothing can be added (#397).

Skipped where toga_dummy isn't installed, such as on device.
"""

import os

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga

from mypystub import ui
from tests.support_ui import tap


def shown(proto: ui.Prototype) -> bool:
    """Whether the row above the list takes part in the layout."""
    assert proto.list_actions_row is not None
    return proto.list_actions_row.style.display != "none"


def test_the_row_is_the_one_above_the_list(proto: ui.Prototype) -> None:
    assert proto.new_button.parent is proto.list_actions_row


def test_hidden_where_nothing_can_be_added_and_back_in_documents(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Out of the layout at the top and in Examples, so no empty gutter."""
    assert shown(proto)  # the fixture has Documents open
    tap(proto, "a", monkeypatch, app)
    assert shown(proto)
    tap(proto, "..", monkeypatch, app)
    tap(proto, "..", monkeypatch, app)  # the top
    assert not shown(proto)
    tap(proto, "Examples", monkeypatch, app)
    assert not shown(proto)
    tap(proto, "..", monkeypatch, app)
    tap(proto, "Documents", monkeypatch, app)
    assert shown(proto)


def test_shown_while_any_button_works(proto: ui.Prototype) -> None:
    """Only a row with nothing usable hides; otherwise the rest are greyed."""
    proto.list_action_buttons = [
        (proto.new_button, lambda: False),
        (proto.paste_button, lambda: True),
    ]
    proto.update_list_actions()
    assert shown(proto)
    assert not proto.new_button.enabled and proto.paste_button.enabled
    proto.list_action_buttons = [
        (b, lambda: False) for b, _ in proto.list_action_buttons
    ]
    proto.update_list_actions()
    assert not shown(proto)
