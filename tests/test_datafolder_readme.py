"""The data folder's README.txt, so Files shows it, and the old README moved in."""

from __future__ import annotations

import inspect
from pathlib import Path

from mypystub import app, datafolder, row_info


def test_an_empty_data_folder_gets_a_readme_the_list_shows(tmp_path: Path) -> None:
    data = tmp_path / "data"
    made = datafolder.ensure_readme(data)
    assert made == data / "README.txt"
    assert made is not None
    assert made.read_text(encoding="utf-8") == datafolder.README_TEXT
    assert row_info.find_readme(data) == made


def test_androids_old_readme_is_moved_in_with_txt(tmp_path: Path) -> None:
    files = tmp_path / "files"
    data = files / "data"
    data.mkdir(parents=True)
    (files / "README").write_text("This folder is used for logging by this app")
    made = datafolder.ensure_readme(data, files)
    assert made == data / "README.txt"
    assert made is not None
    assert made.read_text() == "This folder is used for logging by this app"
    assert not (files / "README").exists()


def test_a_folder_with_a_readme_is_left_alone(tmp_path: Path) -> None:
    files = tmp_path / "files"
    data = files / "data"
    data.mkdir(parents=True)
    (data / "README.md").write_text("# Mine\n")
    (files / "README").write_text("old")
    assert datafolder.ensure_readme(data, files) is None
    assert sorted(p.name for p in data.iterdir()) == ["README.md"]
    assert (files / "README").read_text() == "old"  # not moved over a README


def test_ios_keeps_its_readme_without_an_extension(tmp_path: Path) -> None:
    """On iOS the data folder is Documents, where the old README already is."""
    (tmp_path / "README").write_text("old")
    assert datafolder.ensure_readme(tmp_path) is None
    assert not (tmp_path / "README.txt").exists()


def test_startup_makes_it_after_removing_the_link() -> None:
    source = inspect.getsource(app.MyApp.prepare_folders)
    assert source.index("remove_link") < source.index("ensure_readme")
