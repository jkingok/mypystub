"""Zips of files dated before 1980, as Android gives files unpacked from the APK.

ZIP can't record a time before 1980, and ``zipfile`` refuses such files unless
told to clamp them. Every zip the app writes must clamp, so Backup, Share and
the copies kept in ``backups/`` work whatever a file's date. These tests are
plain logic (no Toga), so they also run on device with ``briefcase run --test``.
"""

from __future__ import annotations

import ast
import os
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from mypystub import backups, share_items, ui_helpers, versions

SRC = Path(backups.__file__).resolve().parent
WHEN = datetime(2026, 12, 17, 12, 0, 0)


def age(root: Path, seconds: float = 0) -> None:
    """Date every file and folder under `root` (and `root`) at `seconds`."""
    for path in [root, *root.rglob("*")]:
        os.utime(path, (seconds, seconds))


@pytest.fixture
def home(tmp_path: Path) -> tuple[Path, Path]:
    """Documents and config whose files are all dated 1 January 1970."""
    documents, config = tmp_path / "docs", tmp_path / "config"
    (documents / "proj" / "src").mkdir(parents=True)
    (documents / "tool.py").write_text("print(1)\n")
    (documents / "proj" / "src" / "app.py").write_text("x = 1\n")
    (documents / "data.bin").write_bytes(bytes(range(256)))
    config.mkdir()
    (config / "launcher.toml").write_text("resume = true\n")
    age(documents)
    age(config)
    return documents, config


def contents(root: Path) -> dict[str, bytes]:
    """Every file under `root` by relative path, ignoring kept old versions."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and versions.BACKUPS not in p.relative_to(root).parts
    }


def test_backup_of_files_dated_1970_is_made(
    home: tuple[Path, Path], tmp_path: Path
) -> None:
    documents, config = home
    archive = backups.create(documents, config, tmp_path / "out", "MyPyStub", "1", WHEN)
    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None
        info = zf.getinfo("documents/tool.py")
    assert info.date_time == (1980, 1, 1, 0, 0, 0)  # clamped, not refused


def test_backup_of_files_dated_past_2107_is_made(
    home: tuple[Path, Path], tmp_path: Path
) -> None:
    documents, config = home
    age(documents, datetime(2110, 1, 1).timestamp())
    archive = backups.create(documents, config, tmp_path / "out", "MyPyStub", "1", WHEN)
    with zipfile.ZipFile(archive) as zf:
        assert zf.getinfo("documents/tool.py").date_time[0] == 2107


@pytest.mark.parametrize("seconds", [0, WHEN.timestamp()], ids=["1970", "2026"])
def test_backup_and_restore_round_trip_into_an_empty_home(
    home: tuple[Path, Path], tmp_path: Path, seconds: float
) -> None:
    """What comes back is byte for byte what went in, settings included."""
    documents, config = home
    age(documents, seconds)
    archive = backups.create(documents, config, tmp_path / "out", "MyPyStub", "1", WHEN)
    assert backups.read_manifest(archive)["documents"] == [
        "data.bin",
        "proj",
        "tool.py",
    ]
    new_documents, new_config = tmp_path / "new_docs", tmp_path / "new_config"
    done = backups.restore(archive, new_documents, new_config, now=WHEN)
    assert sorted(done.added) == ["data.bin", "proj", "tool.py"]
    assert not done.replaced and done.config == ["launcher.toml"]
    assert contents(new_documents) == contents(documents)
    assert contents(new_config) == contents(config)


def test_restore_over_changed_work_keeps_it_and_round_trips(
    home: tuple[Path, Path], tmp_path: Path
) -> None:
    """Restoring over edits puts the backup back and keeps the edits aside."""
    documents, config = home
    expected = contents(documents)
    archive = backups.create(documents, config, tmp_path / "out", "MyPyStub", "1", WHEN)
    (documents / "tool.py").write_text("print('edited')\n")
    (documents / "proj" / "src" / "app.py").write_text("x = 2\n")
    age(documents)  # the edits are old-dated too, so keeping them zips old files
    done = backups.restore(archive, documents, config, now=WHEN)
    assert sorted(done.replaced) == ["proj", "tool.py"]
    assert contents(documents) == expected
    assert len(list((documents / versions.BACKUPS).iterdir())) == 2


def test_a_backup_can_be_restored_twice(
    home: tuple[Path, Path], tmp_path: Path
) -> None:
    documents, config = home
    archive = backups.create(documents, config, tmp_path / "out", "MyPyStub", "1", WHEN)
    target = tmp_path / "again"
    backups.restore(archive, target, tmp_path / "c", now=WHEN)
    done = backups.restore(archive, target, tmp_path / "c", now=WHEN)
    assert sorted(done.unchanged) == ["data.bin", "proj", "tool.py"]


def test_keeping_an_old_dated_folder_zips_it(home: tuple[Path, Path]) -> None:
    documents, _ = home
    kept = versions.back_up(documents / "proj", WHEN)
    with zipfile.ZipFile(kept) as zf:
        assert zf.read("src/app.py") == b"x = 1\n"


def test_sharing_an_old_dated_project_zips_it(
    home: tuple[Path, Path], tmp_path: Path
) -> None:
    documents, _ = home
    archive = share_items.zip_project(documents / "proj", tmp_path / "share")
    with zipfile.ZipFile(archive) as zf:
        assert zf.read("proj/src/app.py") == b"x = 1\n"


def test_sharing_old_dated_app_source_zips_it(
    home: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    documents, _ = home
    monkeypatch.setattr(ui_helpers, "SOURCE_DIRS", (documents / "proj",))
    app = SimpleNamespace(
        formal_name="MyPyStub", version="1", paths=SimpleNamespace(cache=tmp_path)
    )
    archive = ui_helpers.create_source_zip(app)  # type: ignore[arg-type]
    with zipfile.ZipFile(archive) as zf:
        assert zf.read("proj/src/app.py") == b"x = 1\n"


def _writers_without_clamping(path: Path) -> list[int]:
    """Lines in `path` that open a ZipFile for writing without clamping times."""
    lines = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name != "ZipFile":
            continue
        mode = node.args[1] if len(node.args) > 1 else None
        mode = mode or next((k.value for k in node.keywords if k.arg == "mode"), None)
        if not (isinstance(mode, ast.Constant) and mode.value in ("w", "a", "x")):
            continue
        clamps = any(
            k.arg == "strict_timestamps"
            and isinstance(k.value, ast.Constant)
            and k.value.value is False
            for k in node.keywords
        )
        if not clamps:
            lines.append(node.lineno)
    return lines


def test_every_zip_the_app_writes_clamps_timestamps() -> None:
    """A new zip writer must pass ``strict_timestamps=False`` too."""
    found = {
        path.relative_to(SRC).as_posix(): lines
        for path in sorted(SRC.rglob("*.py"))
        if "resources" not in path.relative_to(SRC).parts
        and (lines := _writers_without_clamping(path))
    }
    assert found == {}
