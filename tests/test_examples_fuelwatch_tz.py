"""FuelWatch WA runs where Python has no time zone database, such as Android."""

import importlib.util
import sys
import zoneinfo
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from mypystub import ui

PATH = Path(ui.__file__).parent / "resources/examples/contrib/gemini/FuelWatch WA.py"


def no_database(key: str) -> zoneinfo.ZoneInfo:
    raise zoneinfo.ZoneInfoNotFoundError(f"No time zone found with key {key}")


def test_needs_no_time_zone_database(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("toga")
    monkeypatch.setattr(zoneinfo, "ZoneInfo", no_database)
    spec = importlib.util.spec_from_file_location("fuelwatch_wa_tz", PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # for its dataclass
    spec.loader.exec_module(module)

    perth = timezone(timedelta(hours=8))
    noon_utc = datetime(2026, 12, 29, 4, 0, tzinfo=UTC)  # noon in Perth
    assert module.cache_expiry(noon_utc) == datetime(2026, 12, 29, 14, 30, tzinfo=perth)
