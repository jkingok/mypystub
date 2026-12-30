"""Setup's choices for how many backup versions to keep, and where they apply.

Skipped where toga_dummy isn't installed, such as on device.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga

from mypystub import run_backups, ui, versions
from mypystub.backup_limits import MAX_COUNT_SETTING, MAX_DAYS_SETTING, Limits
from tests.support_ui import run


def with_backups(item: Path, *ages: int) -> Path:
    item.write_text("current")
    for days in ages:
        versions.back_up(item, datetime.now() - timedelta(days=days))
    return item


def choices(proto: ui.Prototype) -> tuple[toga.Selection, toga.Selection]:
    count, days = proto.backup_limit_rows()
    return count.selection, days.selection  # type: ignore[attr-defined]


def test_no_limit_until_one_is_chosen(proto: ui.Prototype, config: Path) -> None:
    assert proto.backup_limits == Limits()
    assert [s.value for s in choices(proto)] == ["No limit", "No limit"]


def test_a_choice_is_saved_and_can_be_undone(proto: ui.Prototype, config: Path) -> None:
    tool = with_backups(Path(proto.data_path) / "tool.py", 1, 2, 60)
    count, days = choices(proto)
    count.value, days.value = "1", "1 month"
    assert proto.backup_limits == Limits(1, 30)
    assert [s.value for s in choices(proto)] == ["1", "1 month"]
    assert len(versions.list_backups(tool)) == 3  # choosing deletes nothing
    count.value = days.value = "No limit"
    assert proto.backup_limits == Limits()
    assert MAX_COUNT_SETTING not in config.read_text()


def test_a_hand_edited_number_is_offered(proto: ui.Prototype, config: Path) -> None:
    proto.settings.set_limit(MAX_COUNT_SETTING, 7)
    count, _ = choices(proto)
    assert count.value == "7"
    count.value = "3"
    count.value = "7"
    assert proto.backup_limits.max_count == 7


@pytest.mark.parametrize("value", ["0", "-2", "true", '"5"', "1.5"])
def test_an_unusable_number_is_no_limit(
    proto: ui.Prototype, config: Path, value: str
) -> None:
    config.write_text(f"{MAX_COUNT_SETTING} = {value}\n{MAX_DAYS_SETTING} = {value}\n")
    assert proto.backup_limits == Limits()


def test_an_import_applies_the_limits(
    proto: ui.Prototype,
    app: toga.App,
    config: Path,
    tmp_path: Path,
    messages: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    docs = Path(proto.data_path)
    tool = with_backups(docs / "tool.py", 1, 2, 3)
    source = tmp_path / "new" / "tool.py"
    source.parent.mkdir()
    source.write_text("newer")
    proto.settings.set_limit(MAX_COUNT_SETTING, 2)
    monkeypatch.setattr(proto, "pop_screen", lambda: None)
    proto._pending_import = ("file", str(source), docs)
    run(app, proto._import_pending())
    kept = versions.list_backups(tool)
    assert len(kept) == 2 and kept[0].path.read_text() == "current"


def test_restoring_the_only_backup_swaps_them(
    proto: ui.Prototype, app: toga.App, config: Path
) -> None:
    """The oldest is read before the limits could remove it."""
    tool = Path(proto.data_path) / "tool.py"
    tool.write_text("v1")
    versions.back_up(tool, datetime.now() - timedelta(days=1))
    tool.write_text("v2")
    proto.settings.set_limit(MAX_COUNT_SETTING, 1)

    async def yes(*args: Any) -> bool:
        return True

    async def tell(*args: Any) -> None:
        pass

    s = run_backups.BackupsSection(tool, ask=yes, tell=tell, prune=proto.prune_backups)
    run(app, s.restore(s.found[0]))
    assert tool.read_text() == "v1"
    assert [b.path.read_text() for b in s.found] == ["v2"]


def test_the_start_up_check_covers_documents(
    proto: ui.Prototype, app: toga.App, config: Path
) -> None:
    tool = with_backups(Path(proto.data_path) / "tool.py", 50, 60)
    run(app, proto.prune_all_backups())
    assert len(versions.list_backups(tool)) == 2
    proto.settings.set_limit(MAX_DAYS_SETTING, 7)
    run(app, proto.prune_all_backups())
    assert len(versions.list_backups(tool)) == 1  # the newest, though it's old
