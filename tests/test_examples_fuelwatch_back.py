"""FuelWatch WA's Back and filters: the platform's Back, and a Collapsible.

Skipped where toga_dummy isn't installed, such as on device.
"""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga
from togax_jkingok import Collapsible, _ios_back, back

from mypystub import ui
from tests.support_back_ios import NavigationItem, as_ios, fake_window, fresh
from tests.support_ui import fresh_stack

PATH = Path(ui.__file__).parent / "resources/examples/contrib/gemini/FuelWatch WA.py"


@pytest.fixture
def fw(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The example, imported afresh, offline, keeping its files in tmp_path."""
    spec = importlib.util.spec_from_file_location("fuelwatch_wa_back", PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # for its dataclass
    spec.loader.exec_module(module)

    def storage(subdir: str) -> Path:
        path = tmp_path / subdir
        path.mkdir(exist_ok=True)
        return path

    monkeypatch.setattr(module, "app_storage_dir", storage)
    monkeypatch.setattr(module, "fetch_single_fuel", lambda *args: [])
    monkeypatch.setattr(module, "_fetch_remote_logo_png", lambda domain: None)
    return module


@pytest.fixture
def launcher(proto: ui.Prototype, app: toga.App) -> toga.Widget:
    """The launcher's screen, with nothing pushed over it."""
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


def widgets(root: Any, kind: type) -> list[Any]:
    """Every widget of `kind` under `root`, in order."""
    found = [root] if isinstance(root, kind) else []
    for child in getattr(root, "children", None) or []:
        found += widgets(child, kind)
    return found


def texts(root: Any) -> list[str]:
    """The text of every button under `root`."""
    return [str(b.text) for b in widgets(root, toga.Button)]


def test_filters_are_a_collapsible(
    fw: ModuleType, app: toga.App, launcher: toga.Widget
) -> None:
    fw.build(app)
    screen = app.main_window.content
    (filters,) = widgets(screen, Collapsible)
    assert filters.title == "Filters" and filters.open
    assert len(widgets(filters, toga.Selection)) == 5
    assert not any("Filters" in text for text in texts(screen))
    assert texts(screen)[:2] == ["‹ Back", "Brand Discounts"]
    widgets(screen, toga.Button)[0]._impl.simulate_press()
    assert app.main_window.content is launcher


def test_back_closes_brand_discounts_then_leaves(
    fw: ModuleType, ios: NavigationItem, app: toga.App, launcher: toga.Widget
) -> None:
    fw.build(app)
    window = app.main_window
    screen = window.content
    assert "‹ Back" not in texts(screen)  # the bar's Back instead
    discounts = next(
        b for b in widgets(screen, toga.Button) if b.text == "Brand Discounts"
    )
    discounts._impl.simulate_press()
    assert discounts.text == "‹ Prices"
    _ios_back.tapped()  # Brand Discounts: back to the prices
    assert window.content is screen and discounts.text == "Brand Discounts"
    _ios_back.tapped()  # the prices: back to the launcher
    assert window.content is launcher
    assert len(back._handlers) == 1  # only the launcher's again
