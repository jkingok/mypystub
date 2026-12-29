"""The FuelWatch WA example: feed caching, logo retries and following location.

Skipped where toga_dummy isn't installed, such as on device.
"""

import asyncio
import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import ui
from tests.support_ui import fresh_stack, run, wait_for

WA = ZoneInfo("Australia/Perth")
PATH = Path(ui.__file__).parent / "resources/examples/contrib/gemini/FuelWatch WA.py"


@pytest.fixture
def fw(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The example, imported afresh, keeping its files in tmp_path."""
    spec = importlib.util.spec_from_file_location("fuelwatch_wa", PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # for its dataclass
    spec.loader.exec_module(module)

    def storage(subdir: str) -> Path:
        path = tmp_path / subdir
        path.mkdir(exist_ok=True)
        return path

    monkeypatch.setattr(module, "app_storage_dir", storage)
    return module


@pytest.fixture
def downloads(fw: ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Each feed the example downloads; each returns one station."""
    calls: list[tuple] = []

    def fetch(label: str, product: str, day: str, area: dict, suburb: str) -> list:
        calls.append((label, day, tuple(sorted(area.items())), suburb))
        return [
            fw.StationPrice(label, 180.0, "Servo", "BP", "1 Rd", "Perth", -31.9, 115.8)
        ]

    monkeypatch.setattr(fw, "fetch_single_fuel", fetch)
    monkeypatch.setattr(fw, "_fetch_remote_logo_png", lambda domain: None)
    return calls


def perth(hour: int, minute: int = 0, day: int = 29) -> datetime:
    """A December 2026 time in Perth."""
    return datetime(2026, 12, day, hour, minute, tzinfo=WA)


def test_a_feed_is_fresh_until_fuelwatch_next_publishes(fw: ModuleType) -> None:
    assert fw.cache_expiry(perth(5, 0)) == perth(6, 0)
    assert fw.cache_expiry(perth(10, 0)) == perth(14, 30)
    assert fw.cache_expiry(perth(14, 30)) == perth(6, 0, day=30)
    # A device in another time zone still goes by Perth's clock
    sydney = perth(10, 0).astimezone(ZoneInfo("Australia/Sydney"))
    assert fw.cache_expiry(sydney) == perth(14, 30)


def test_the_cache_keeps_feeds_until_they_go_stale(
    fw: ModuleType, tmp_path: Path
) -> None:
    station = fw.StationPrice("ULP", 180.0, "Servo", "BP", "1 Rd", "Perth", 1.0, 2.0)
    cache = fw.FeedCache(tmp_path / "feeds.json")
    key = fw.FeedCache.key("ULP", "1", "today", {"Region": "25"}, " Perth ")
    cache.put(key, [station], now=perth(7))
    assert cache.get(key, now=perth(14, 29)) == [station]
    assert cache.get(key, now=perth(14, 30)) is None
    assert cache.expires([key, "missing"]) == perth(14, 30)


def test_the_cache_survives_a_restart_but_not_a_stale_feed(
    fw: ModuleType, tmp_path: Path
) -> None:
    station = fw.StationPrice("ULP", 180.0, "Servo", "BP", "1 Rd", "Perth", None, 2.0)
    path = tmp_path / "feeds.json"
    now = datetime.now(WA)
    fw.FeedCache(path).put("fresh", [station], now=now)
    fw.FeedCache(path).put("stale", [station], now=perth(7, day=1))
    reopened = fw.FeedCache(path)
    assert reopened.get("fresh") == [station]
    assert reopened.get("stale") is None


def test_fetch_prices_downloads_only_what_is_missing(
    fw: ModuleType, downloads: list[tuple], tmp_path: Path
) -> None:
    cache = fw.FeedCache(tmp_path / "feeds.json")
    fuels = [("ULP", "1"), ("Diesel", "4")]
    fw.fetch_prices(fuels[:1], "today", {"Region": "25"}, "", cache)
    fw.fetch_prices(fuels, "today", {"Region": "25"}, "", cache)
    assert [call[0] for call in downloads] == ["ULP", "Diesel"]


def test_a_brand_without_a_logo_is_not_asked_for_again(
    fw: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    monkeypatch.setattr(fw, "_fetch_remote_logo_png", lambda d: asked.append(d))
    first = fw.brand_icon_path("Nobody Fuels")
    second = fw.brand_icon_path("Nobody Fuels")
    assert first == second and first.name.startswith("badge_")
    assert asked == ["nobodyfuels.com.au"]
    assert not fw.needs_logo_fetch("Nobody Fuels")


def widgets(root: Any, kind: type) -> list[Any]:
    """Every widget of `kind` under `root`, in order."""
    found = [root] if isinstance(root, kind) else []
    for child in getattr(root, "children", None) or []:
        found += widgets(child, kind)
    return found


@pytest.fixture
def screen(
    fw: ModuleType, downloads: list[tuple], app: toga.App, proto: ui.Prototype
) -> Any:
    """The example's screen, once its first search has shown."""
    fresh_stack(proto)
    fw.build(app)
    content = app.main_window.content
    stations = widgets(content, toga.DetailedList)[0]
    wait_for(app, lambda: len(stations.data) == 1)
    yield content
    widgets(content, toga.Button)[0]._impl.simulate_press()  # Back


def test_sorting_and_old_filters_dont_download_again(
    screen: Any, downloads: list[tuple], app: toga.App
) -> None:
    _, _, area, _, order = widgets(screen, toga.Selection)[:5]
    stations = widgets(screen, toga.DetailedList)[0]
    order.value = order.items[1].value  # distance
    order.value = order.items[0].value  # price
    area.value = area.items[1].value
    wait_for(app, lambda: len(downloads) == 2)
    area.value = area.items[0].value  # back to the first area: cached
    run(app, asyncio.sleep(0.05))
    assert len(downloads) == 2
    assert len(stations.data) == 1


def test_distance_sort_follows_the_location(
    screen: Any, app: toga.App, downloads: list[tuple]
) -> None:
    order = widgets(screen, toga.Selection)[4]
    stations = widgets(screen, toga.DetailedList)[0]
    status = widgets(screen, toga.Label)
    order.value = order.items[1].value
    wait_for(app, lambda: "km" in stations.data[0].subtitle)
    first = stations.data[0].subtitle
    # Pull to refresh takes a new fix (the dummy backend moves each time)
    stations._impl.stimulate_refresh()
    wait_for(app, lambda: stations.data[0].subtitle != first)
    assert len(downloads) == 1
    assert any("crow-flies" in str(label.text) for label in status)
