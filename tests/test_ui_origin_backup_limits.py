"""Updates, and adding something again, keep to Setup's backup limits.

Skipped where toga_dummy isn't installed, such as on device.
"""

from pathlib import Path

import httpx2
import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import backup_limits, ui, versions
from tests.support_origins import Internet
from tests.support_ui import run

URL = "https://x.org/hello.py"


@pytest.fixture
def net(
    proto: ui.Prototype,
    config: Path,
    messages: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> Internet:
    """A pretend internet, Yes to every question, and one backup kept."""

    async def yes(title: str, text: str) -> bool:
        return True

    internet = Internet()
    monkeypatch.setattr(proto, "origin_client", internet.client)
    monkeypatch.setattr(proto, "ask", yes)
    proto.settings.set_limit(backup_limits.MAX_COUNT_SETTING, 1)
    return internet


def older_backup(item: Path) -> None:
    """A backup of `item` from before."""
    folder = versions.backups_folder(item)
    folder.mkdir(exist_ok=True)
    (folder / "hello.2020-01-01T000000.py").write_text("old")


def add(proto: ui.Prototype, app: toga.App) -> None:
    proto.open_internet(URL)
    run(app, proto.find_on_internet())
    run(app, proto.add_arrival())


def test_the_limits_apply_to_updates_and_to_adding_again(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet
) -> None:
    item = docs / "hello.py"
    net.pages[URL] = httpx2.Response(200, content=b"one")
    add(proto, app)
    older_backup(item)
    net.pages[URL] = httpx2.Response(200, content=b"two")
    run(app, proto.check_now(item))
    assert item.read_text() == "two"
    assert [b.path.read_text() for b in versions.list_backups(item)] == ["one"]
    versions.list_backups(item)[0].path.unlink()
    older_backup(item)
    net.pages[URL] = httpx2.Response(200, content=b"three")
    add(proto, app)
    assert item.read_text() == "three"
    assert [b.path.read_text() for b in versions.list_backups(item)] == ["two"]
