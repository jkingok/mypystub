"""Limits on backup versions: by number and age, always keeping the newest."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mypystub import backup_limits, versions
from mypystub.backup_limits import Limits

NOW = datetime(2026, 12, 30, 9, 0, 0)


def with_backups(item: Path, *ages: int) -> Path:
    """`item` as a script, with a backup made each number of days ago."""
    item.parent.mkdir(parents=True, exist_ok=True)
    item.write_text("current")
    for days in ages:
        versions.back_up(item, NOW - timedelta(days=days))
    return item


def ages(item: Path) -> list[int]:
    """How many days old each of `item`'s backups is, newest first."""
    return [(NOW - b.when).days for b in versions.list_backups(item)]


@pytest.mark.parametrize(
    ("limits", "left"),
    [
        (Limits(), [1, 5, 40, 400]),
        (Limits(max_count=2), [1, 5]),
        (Limits(max_days=30), [1, 5]),
        (Limits(max_days=40), [1, 5, 40]),  # exactly at the limit is kept
        (Limits(max_count=3, max_days=7), [1, 5]),  # over either limit goes
        (Limits(max_count=1, max_days=365), [1]),
        (Limits(max_days=10**12), [1, 5, 40, 400]),
    ],
)
def test_what_is_over_either_limit_goes(
    tmp_path: Path, limits: Limits, left: list[int]
) -> None:
    tool = with_backups(tmp_path / "tool.py", 1, 5, 40, 400)
    backup_limits.prune(tool, limits, NOW)
    assert ages(tool) == left


def test_the_newest_is_kept_however_old(tmp_path: Path) -> None:
    tool = with_backups(tmp_path / "tool.py", 100, 200)
    backup_limits.prune(tool, Limits(max_count=0, max_days=7), NOW)
    assert ages(tool) == [100]


def test_only_that_items_backups_are_touched(tmp_path: Path) -> None:
    tool = with_backups(tmp_path / "tool.py", 1, 2)
    other = with_backups(tmp_path / "other.py", 1, 2)
    mine = tmp_path / "backups" / "notes.txt"
    mine.write_text("not a backup")
    backup_limits.prune(tool, Limits(max_count=1), NOW)
    assert ages(tool) == [1] and ages(other) == [1, 2] and mine.exists()


def test_one_that_cannot_be_removed_does_not_stop_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = with_backups(tmp_path / "tool.py", 1, 2, 3)
    delete = versions.delete

    def stuck(path: Path) -> None:
        if path == versions.list_backups(tool)[1].path:
            raise PermissionError("busy")
        delete(path)

    monkeypatch.setattr(versions, "delete", stuck)
    backup_limits.prune(tool, Limits(max_count=1), NOW)
    assert ages(tool) == [1, 2]


def test_everything_in_documents_is_covered(tmp_path: Path) -> None:
    top = with_backups(tmp_path / "tool.py", 50, 60)
    nested = with_backups(tmp_path / "games" / "old" / "snake.py", 1, 60)
    project = tmp_path / "proj"
    project.mkdir()
    (project / "pyproject.toml").write_text("")
    for days in (1, 60):
        versions.back_up(project, NOW - timedelta(days=days))
    backup_limits.prune_all(tmp_path, Limits(max_days=30), NOW)
    assert (ages(top), ages(nested), ages(project)) == ([50], [1], [1])


def test_a_projects_own_files_and_deleted_items_are_left_alone(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    inside = with_backups(project / "main.py", 1, 60)
    (project / "pyproject.toml").write_text("")
    gone = with_backups(tmp_path / "gone.py", 1, 60)
    gone.unlink()
    assert backup_limits.prune_all(tmp_path, Limits(max_count=1), NOW) == []
    assert ages(inside) == [1, 60] and ages(gone) == [1, 60]


def test_a_missing_documents_folder_is_not_an_error(tmp_path: Path) -> None:
    assert backup_limits.prune_all(tmp_path / "no", Limits(max_count=1), NOW) == []
