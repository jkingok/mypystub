"""The Bank Tracker example: its interest sums, and Back a screen at a time.

Skipped where toga_dummy isn't installed, such as on device.
"""

import datetime as dt
import importlib.util
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack
from togax_jkingok import _ios_back, back

PATH = Path(ui.__file__).parent / "resources/examples/contrib/claude/Bank Tracker.py"


@pytest.fixture
def tracker() -> ModuleType:
    """The example, imported afresh."""
    spec = importlib.util.spec_from_file_location("bank_tracker", PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def launcher(
    proto: ui.Prototype,
    app: toga.App,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> toga.Widget:
    """The launcher's screen, with the app's data folder in tmp_path."""
    monkeypatch.setattr(type(app.paths), "data", property(lambda s: tmp_path))
    fresh_stack(proto)
    return app.main_window.content


@pytest.fixture
def ios(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, launcher: toga.Widget
) -> NavigationItem:
    """Back as on iOS, with the launcher's handler added first."""
    fresh(monkeypatch)
    proto._back_added = False
    bar = NavigationItem()
    as_ios(monkeypatch, fake_window(bar))
    proto.apply_back()
    return bar


def buttons(root: Any) -> set[str]:
    """The text of every button under `root`."""
    found = {str(root.text)} if isinstance(root, toga.Button) else set()
    if isinstance(root, toga.ScrollContainer):
        return buttons(root.content)
    for child in getattr(root, "children", None) or []:
        found |= buttons(child)
    return found


def test_tiers_are_marginal(tracker: ModuleType) -> None:
    tiers = [{"up_to": 100_000, "rate": 600}, {"up_to": None, "rate": 500}]
    # $1,000 at 6%, then $500 at 5%
    assert tracker.tiered_numerator(150_000, tiers) == 100_000 * 600 + 50_000 * 500
    assert tracker.tiered_numerator(-5, tiers) == 0
    with pytest.raises(ValueError):
        tracker.validate_tiers([{"up_to": None, "rate": 1}, {"up_to": 5, "rate": 1}])


def test_a_month_of_interest_is_rounded_once(tracker: ModuleType) -> None:
    acct = {
        "opening_date": "2026-11-01",
        "opening_balance": 100_000,
        "transactions": [],
        "rates": [{"from": "2026-11-01", "tiers": [{"up_to": None, "rate": 500}]}],
    }
    nov = dt.date(2026, 11, 1)
    exact = tracker.accrual(acct, nov, tracker.next_month(nov))
    assert exact == Fraction(100_000 * 500 * 30, 10000 * 365)
    assert tracker.unpaid_interest(acct, dt.date(2026, 12, 5)) == [
        {"month": "2026-11", "amount": 411, "pay_date": dt.date(2026, 12, 1)}
    ]


def test_goes_back_a_screen_at_a_time(
    tracker: ModuleType, ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    tracker.build(app)
    window = app.main_window
    assert window.title == "Bank Tracker"
    assert buttons(window.content) == {"➕ Transaction", "Accounts"}
    shown = next(o for o in back._handlers[-1] if hasattr(o, "__self__")).__self__
    shown.show_list()
    assert window.title == "Accounts"
    _ios_back.tapped()  # the list: back to the welcome screen
    assert window.title == "Bank Tracker"
    _ios_back.tapped()  # the welcome screen: back to the launcher
    assert window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again


def test_keeps_its_back_button_on_desktop(
    tracker: ModuleType,
    app: toga.App,
    launcher: toga.Widget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(back, "PLATFORM", "darwin")
    tracker.build(app)
    assert "‹ Back" in buttons(app.main_window.content)
