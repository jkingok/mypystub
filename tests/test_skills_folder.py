"""The skills as files in a Skills folder the List doesn't show (#383)."""

import os
from pathlib import Path

import pytest

from mypystub import scan, skills_folder


def test_ios_and_android_get_copies(tmp_path: Path) -> None:
    for platform in ("ios", "android"):
        data = tmp_path / platform
        folder = skills_folder.refresh(data, platform)
        for skill in skills_folder.SKILLS:
            path = skill.path_in(folder)
            assert path.is_file() and not path.is_symlink()
            assert path.read_text(encoding="utf-8") == skills_folder.bundled(
                skill
            ).read_text(encoding="utf-8")


def test_desktop_gets_links(tmp_path: Path) -> None:
    folder = skills_folder.refresh(tmp_path, "darwin")
    path = skills_folder.SCRIPT.path_in(folder)
    assert path.is_symlink()
    assert path.read_text(encoding="utf-8").startswith("---\nname: mypystub-script")


def test_a_failed_link_falls_back_to_a_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_links(self: Path, target: object) -> None:
        raise OSError("no symbolic links here")

    monkeypatch.setattr(Path, "symlink_to", no_links)
    folder = skills_folder.refresh(tmp_path, "win32")
    path = skills_folder.APP.path_in(folder)
    assert path.is_file() and not path.is_symlink()


def test_an_unchanged_copy_is_left_alone(tmp_path: Path) -> None:
    folder = skills_folder.refresh(tmp_path, "ios")
    path = skills_folder.SCRIPT.path_in(folder)
    os.utime(path, (1, 1))
    skills_folder.refresh(tmp_path, "ios")
    assert path.stat().st_mtime == 1


def test_a_stale_copy_is_brought_up_to_date(tmp_path: Path) -> None:
    folder = skills_folder.refresh(tmp_path, "android")
    path = skills_folder.SCRIPT.path_in(folder)
    path.write_text("old", encoding="utf-8")
    skills_folder.refresh(tmp_path, "android")
    assert path.read_text(encoding="utf-8") != "old"


def test_the_folder_is_hidden_from_the_list_and_counts(tmp_path: Path) -> None:
    (tmp_path / "tool.py").write_text('"""A tool."""\n')
    skills_folder.refresh(tmp_path, "ios")
    assert skills_folder.is_hidden(tmp_path / skills_folder.FOLDER)
    rows = scan.scan_all_prototypes(tmp_path)
    assert [r["title"] for r in rows] == ["tool"]
    assert scan.folder_summary(tmp_path) == scan.folder_summary(
        _without_skills(tmp_path)
    )


def _without_skills(root: Path) -> Path:
    other = root.parent / "plain"
    other.mkdir()
    (other / "tool.py").write_text('"""A tool."""\n')
    return other


def test_labels_choose_skills_and_default_to_the_script_skill() -> None:
    assert skills_folder.by_label(skills_folder.APP.label) is skills_folder.APP
    assert skills_folder.by_label("") is skills_folder.SCRIPT
    assert skills_folder.APP.url.endswith("/skills/mypystub-app/SKILL.md")


def test_each_skill_is_a_folder_holding_skill_md(tmp_path: Path) -> None:
    """The Agent Skills layout, so the folder can be installed as it is."""
    folder = skills_folder.refresh(tmp_path, "ios")
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")) == [
        "mypystub-app/SKILL.md",
        "mypystub-script/SKILL.md",
    ]
