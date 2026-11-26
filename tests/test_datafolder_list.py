"""What the List shows of the data folder and its link (#351)."""

import subprocess
from pathlib import Path

import pytest

from mypystub import datafolder, files_app, scan


def test_the_scanner_skips_the_names_it_is_given(tmp_path: Path) -> None:
    (tmp_path / "chaquopy").mkdir()
    (tmp_path / "keep").mkdir()
    (tmp_path / "top.py").write_text('"""Top."""\n')
    names = [
        e["title"] if isinstance(e, dict) else getattr(e, "title", None)
        for e in scan.scan_all_prototypes(tmp_path, skip=frozenset({"chaquopy"}))
    ]
    assert "chaquopy" not in " ".join(str(n) for n in names)
    assert any("keep" in str(n) for n in names)


def test_the_list_hides_android_internals_only_at_the_old_folder(
    tmp_path: Path,
) -> None:
    old = tmp_path / "files"
    (old / "chaquopy").mkdir(parents=True)
    (old / "config").mkdir()
    (old / "scripts").mkdir()
    assert datafolder.hidden_names("android", old, old) == datafolder.ANDROID_INTERNAL
    listed = [
        str(getattr(e, "title", e))
        for e in scan.scan_all_prototypes(
            old, skip=datafolder.hidden_names("android", old, old)
        )
    ]
    assert not any("chaquopy" in n or "config" in n for n in listed)


def test_macos_finder_is_asked_to_show_the_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def run(args: list[str], check: bool) -> subprocess.CompletedProcess[bytes]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(files_app.sys, "platform", "darwin")
    monkeypatch.setattr(files_app.subprocess, "run", run)
    assert files_app.open_in_files(tmp_path) is True
    assert calls == [["open", str(tmp_path)]]
